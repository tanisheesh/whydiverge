"""Walks each file and reports possible sources."""

import ast
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from whydiverge.scan import rules
from whydiverge.scan.project import Module, Project, Skipped, python_files
from whydiverge.scan.rules import Rule
from whydiverge.scan.sets import SetNames

_RANK = {"high": 0, "medium": 1, "low": 2}
_LOWER = "low"
_ITERATING_CALLS = {
    "list",
    "tuple",
    "enumerate",
    "iter",
    "map",
    "filter",
    "zip",
    "reversed",
    "next",
}
_TEXT_CALLS = {"print", "str", "repr"}


@dataclass(frozen=True)
class Finding:
    """One line that may make two runs differ."""

    file: str
    line: int
    end_line: int
    category: str
    symbol: str
    reason: str
    confidence: str
    controlled: bool

    def to_dict(self) -> dict[str, Any]:
        """Plain data for JSON."""
        return asdict(self)


@dataclass(frozen=True)
class ScanResult:
    """Findings, most likely first, and the files that could not be read."""

    findings: list[Finding]
    skipped: list[Skipped]
    files: int


def scan(path: Path) -> ScanResult:
    """Scan a file or a folder."""
    files = python_files(path)
    project = Project(path, files)
    findings: set[Finding] = set()
    for module in project.modules:
        visitor = _Visitor(project, module)
        visitor.visit(module.tree)
        findings.update(visitor.findings)
    ordered = sorted(findings, key=lambda f: (_RANK[f.confidence], f.file, f.line, f.symbol))
    return ScanResult(ordered, project.skipped, len(files))


class _Visitor(ast.NodeVisitor):
    def __init__(self, project: Project, module: Module) -> None:
        self._project = project
        self._module = module
        self._sets = SetNames()
        self._sets.collect(module.tree.body)
        self._order_free = 0
        self._called: set[int] = set()
        self._thread_classes = self._find_thread_classes()
        self.findings: list[Finding] = []

    def _find_thread_classes(self) -> set[str]:
        return {
            node.name
            for node in ast.walk(self._module.tree)
            if isinstance(node, ast.ClassDef)
            and any(self._name(base) == "threading.Thread" for base in node.bases)
        }

    def _name(self, node: ast.expr) -> str | None:
        return self._project.resolve(self._module, node)

    def _add(self, node: ast.expr, rule: Rule, symbol: str, line: int | None = None) -> None:
        confidence, reason = rule.confidence, rule.reason
        if self._order_free and (
            rule.category in ("hashseed", "dirorder") or rule is rules.SET_OF_OBJECTS
        ):
            confidence = _LOWER
            reason += "; the surrounding call hides the order"
        start = line or node.lineno
        end = max(start, node.end_lineno or start) if line is None else start
        self.findings.append(
            Finding(
                self._module.display,
                start,
                end,
                rule.category,
                symbol,
                reason,
                confidence,
                rule.controlled,
            )
        )

    # Scopes

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._function(node)

    def _function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        for expression in [*node.decorator_list, *node.args.defaults, *node.args.kw_defaults]:
            if expression is not None:
                self.visit(expression)
        outer, self._sets = self._sets, SetNames(self._sets)
        self._sets.collect(node.body, node.args)
        for statement in node.body:
            self.visit(statement)
        self._sets = outer

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for child in ast.walk(node):
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
                self._sets.collect(child.body)
        self.generic_visit(node)

    # Calls and references

    def visit_Call(self, node: ast.Call) -> None:
        self._called.add(id(node.func))
        name = self._name(node.func)
        rule = rules.RULES.get(name) if name else None
        arguments = len(node.args) + len(node.keywords)
        if rule is not None and name is not None:
            limit = rule.source_up_to_args
            if limit is None or arguments <= limit:
                self._add(node, rule, name)
        elif isinstance(node.func, ast.Name) and node.func.id in self._thread_classes:
            self._add(node, rules.RULES["threading.Thread"], node.func.id)
        elif isinstance(node.func, ast.Attribute):
            self._method(node, node.func)
        self._set_arguments(node, name)
        hides_order = name in rules.ORDER_FREE
        self.visit(node.func)
        self._order_free += hides_order
        for argument in [*node.args, *(keyword.value for keyword in node.keywords)]:
            self.visit(argument)
        self._order_free -= hides_order

    def _method(self, node: ast.Call, func: ast.Attribute) -> None:
        method = func.attr
        rule = rules.METHOD_RULES.get(method)
        if rule is None and method in rules.PATH_METHODS and self._looks_like_path(func.value):
            rule = rules.PATH_METHODS[method]
        if rule is None and method == "pop" and not node.args and self._sets.is_set(func.value):
            self._set_order(node, func.value, rules.SET_POP, ".pop")
            return
        if rule is not None:
            self._add(node, rule, f".{method}")

    def _set_order(self, node: ast.expr, used: ast.expr, rule: Rule, symbol: str) -> None:
        """Order comes from the hash seed for strings, and from addresses for plain objects."""
        self._add(node, rule, symbol)
        if self._sets.may_hold_objects(used):
            self._add(node, rules.SET_OF_OBJECTS, symbol)

    def _looks_like_path(self, node: ast.expr) -> bool:
        if isinstance(node, ast.Call):
            return (self._name(node.func) or "").startswith("pathlib.")
        if isinstance(node, ast.BinOp):
            return self._looks_like_path(node.left)
        text = ast.unparse(node).lower()
        return any(hint in text for hint in ("path", "dir", "root", "folder"))

    def _set_arguments(self, node: ast.Call, name: str | None) -> None:
        is_join = isinstance(node.func, ast.Attribute) and node.func.attr in ("join", "extend")
        for argument in node.args:
            value = argument.value if isinstance(argument, ast.Starred) else argument
            if not self._sets.is_set(value):
                continue
            if name in _TEXT_CALLS and not isinstance(argument, ast.Starred):
                self._set_order(node, value, rules.SET_TEXT, name or "")
            elif name in _ITERATING_CALLS or is_join or isinstance(argument, ast.Starred):
                self._set_order(node, value, rules.SET_ORDER, "set iteration")
            elif name in ("sorted", "min", "max", "sum"):
                self._order_free += 1
                self._set_order(node, value, rules.SET_ORDER, "set iteration")
                self._order_free -= 1

    def visit_Name(self, node: ast.Name) -> None:
        self._reference(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        self._reference(node)
        self.generic_visit(node)

    def _reference(self, node: ast.Name | ast.Attribute) -> None:
        """A source passed around without being called, like ``key=time.time``."""
        if id(node) in self._called or not isinstance(node.ctx, ast.Load):
            return
        name = self._name(node)
        rule = rules.RULES.get(name) if name else None
        if rule is None or name is None or name == "random.Random" or rule.category == "threads":
            return
        # Only functions: classes and `id` used as a variable name would mislead.
        if "." in name and rule.category in ("clock", "rng", "entropy", "dirorder"):
            self._add(node, rule, f"{name} (passed as a value)")

    # Iteration over sets

    def visit_For(self, node: ast.For) -> None:
        self._iteration(node.iter)
        self.generic_visit(node)

    def _comprehension(self, node: ast.expr, generators: list[ast.comprehension]) -> None:
        for generator in generators:
            self._iteration(generator.iter)
        self.generic_visit(node)

    def visit_ListComp(self, node: ast.ListComp) -> None:
        self._comprehension(node, node.generators)

    def visit_DictComp(self, node: ast.DictComp) -> None:
        self._comprehension(node, node.generators)

    def visit_GeneratorExp(self, node: ast.GeneratorExp) -> None:
        self._comprehension(node, node.generators)

    def visit_SetComp(self, node: ast.SetComp) -> None:
        self._order_free += 1
        self._comprehension(node, node.generators)
        self._order_free -= 1

    def _iteration(self, iterated: ast.expr) -> None:
        if self._sets.is_set(iterated):
            self._set_order(iterated, iterated, rules.SET_ORDER, "set iteration")

    def visit_List(self, node: ast.List) -> None:
        for element in node.elts:
            if isinstance(element, ast.Starred) and self._sets.is_set(element.value):
                self._set_order(element.value, element.value, rules.SET_ORDER, "set iteration")
        self.generic_visit(node)

    visit_Tuple = visit_List  # type: ignore[assignment]  # noqa: N815

    def visit_FormattedValue(self, node: ast.FormattedValue) -> None:
        if self._sets.is_set(node.value):
            self._set_order(node.value, node.value, rules.SET_TEXT, "f-string")
        self.generic_visit(node)
