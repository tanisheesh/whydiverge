"""Guesses which expressions are sets, from literals, calls, annotations and assignments."""

import ast

_SET_METHODS = {"union", "intersection", "difference", "symmetric_difference", "copy"}
_SET_OPERATORS = (ast.BitOr, ast.BitAnd, ast.Sub, ast.BitXor)
_SET_TYPES = {"set", "frozenset", "Set", "FrozenSet", "AbstractSet", "MutableSet"}


def _annotated_as_set(annotation: ast.expr | None) -> bool:
    if isinstance(annotation, ast.Subscript):
        annotation = annotation.value
    if isinstance(annotation, ast.Attribute):
        return annotation.attr in _SET_TYPES
    return isinstance(annotation, ast.Name) and annotation.id in _SET_TYPES


def _key(node: ast.expr) -> str | None:
    """Names and ``self.x`` attributes can be tracked, other targets cannot."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return f"{node.value.id}.{node.attr}"
    return None


class SetNames:
    """Names that hold a set somewhere in a scope.

    One table per function, on top of the module's table. Attributes of
    ``self`` are shared by the whole module, since classes are rarely so
    similar that this misleads.
    """

    def __init__(self, parent: "SetNames | None" = None) -> None:
        self._parent = parent
        self._names: set[str] = set()
        self._other: set[str] = set()
        self._opaque: set[str] = set()

    def collect(self, body: list[ast.stmt], arguments: ast.arguments | None = None) -> None:
        """Read the assignments of one scope. Nested functions are left out."""
        if arguments is not None:
            for argument in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]:
                table = self._names if _annotated_as_set(argument.annotation) else self._other
                table.add(argument.arg)
        # Two passes, so that `b = a` works when `a` is assigned further down.
        for _ in range(2):
            for node in _own_nodes(body):
                self._assignment(node)

    def _assignment(self, node: ast.AST) -> None:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                self._bind(target, node.value, self.is_set(node.value))
        elif isinstance(node, ast.AnnAssign):
            is_set = _annotated_as_set(node.annotation) or (
                node.value is not None and self.is_set(node.value)
            )
            self._bind(node.target, node.value, is_set)
        elif isinstance(node, ast.NamedExpr):
            self._bind(node.target, node.value, self.is_set(node.value))

    def _bind(self, target: ast.expr, value: ast.expr | None, is_set: bool) -> None:
        key = _key(target)
        if key is None:
            return
        owner = self._root() if "." in key else self
        (owner._names if is_set else owner._other).add(key)
        if is_set and (value is None or self.may_hold_objects(value)):
            owner._opaque.add(key)

    def _root(self) -> "SetNames":
        return self if self._parent is None else self._parent._root()

    def _known(self, key: str) -> bool:
        if key in self._names:
            return True
        if key in self._other or self._parent is None:
            return False
        return self._parent._known(key)

    def _is_opaque(self, key: str) -> bool:
        if key in self._names:
            return key in self._opaque
        return self._parent is None or self._parent._is_opaque(key)

    def may_hold_objects(self, node: ast.expr) -> bool:
        """Could this set hold objects that hash by address? No if all elements are constants."""
        if isinstance(node, ast.Set):
            return not all(isinstance(element, ast.Constant) for element in node.elts)
        if isinstance(node, ast.BinOp):
            # `a - b` and `a & b` only hold elements of `a`, the others may add from `b`.
            narrowing = isinstance(node.op, ast.Sub | ast.BitAnd)
            return self.may_hold_objects(node.left) or (
                not narrowing and self.may_hold_objects(node.right)
            )
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.args:
            source = node.args[0]
            if isinstance(source, ast.List | ast.Tuple | ast.Set):
                return not all(isinstance(element, ast.Constant) for element in source.elts)
            return not isinstance(source, ast.Constant)
        key = _key(node)
        return key is None or self._is_opaque(key)

    def is_set(self, node: ast.expr) -> bool:
        """Does this expression evaluate to a set, as far as we can tell?"""
        if isinstance(node, ast.Set | ast.SetComp):
            return True
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                return node.func.id in ("set", "frozenset")
            if isinstance(node.func, ast.Attribute):
                return node.func.attr in _SET_METHODS and self.is_set(node.func.value)
        if isinstance(node, ast.BinOp) and isinstance(node.op, _SET_OPERATORS):
            return self.is_set(node.left) or self.is_set(node.right)
        if isinstance(node, ast.IfExp):
            return self.is_set(node.body) or self.is_set(node.orelse)
        key = _key(node)
        return key is not None and self._known(key)


def _own_nodes(body: list[ast.stmt]) -> list[ast.AST]:
    found: list[ast.AST] = []
    todo: list[ast.AST] = list(reversed(body))
    while todo:
        node = todo.pop()
        found.append(node)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda | ast.ClassDef):
            continue
        todo.extend(reversed(list(ast.iter_child_nodes(node))))
    return found
