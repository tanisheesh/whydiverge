"""Resolves names across the files of a project."""

import ast
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

_MAX_HOPS = 10
_SKIP = {
    ".git", ".hg", ".venv", "venv", "env", "node_modules", "__pycache__", "build", "dist",
    ".tox", ".nox", ".mypy_cache", ".ruff_cache", ".pytest_cache", "site-packages",
}  # fmt: skip


@dataclass
class Module:
    """One parsed file and the names it binds."""

    path: Path
    display: str
    dotted: str
    tree: ast.Module
    names: dict[str, str] = field(default_factory=dict)
    is_package: bool = False


@dataclass(frozen=True)
class Skipped:
    """A file that could not be parsed."""

    file: str
    error: str


def python_files(path: Path) -> list[Path]:
    """All Python files under ``path``, in a stable order."""
    if path.is_file():
        return [path]
    if not path.exists():
        raise FileNotFoundError(f"no such file or folder: {path}")
    found = [
        file
        for file in path.rglob("*.py")
        if not _SKIP.intersection(file.relative_to(path).parts[:-1])
    ]
    return sorted(found)


class Project:
    """All modules under one root, with an index for cross-module lookups."""

    def __init__(self, root: Path, files: list[Path]) -> None:
        self.modules: list[Module] = []
        self.skipped: list[Skipped] = []
        base = root if root.is_dir() else root.parent
        for file in files:
            display = PurePosixPath(file.relative_to(base)).as_posix()
            try:
                tree = ast.parse(file.read_bytes(), filename=display)
            except (SyntaxError, ValueError) as error:
                self.skipped.append(Skipped(display, str(error)))
                continue
            parts = list(PurePosixPath(display).with_suffix("").parts)
            is_package = parts[-1] == "__init__"
            dotted = ".".join(parts[:-1] if is_package else parts)
            self.modules.append(Module(file, display, dotted, tree, is_package=is_package))
        for module in self.modules:
            _bind_names(module)
        self._by_name: dict[str, Module] = {}
        for module in self.modules:
            # A file may be imported by any suffix of its path (src layouts, sys.path entries).
            pieces = module.dotted.split(".")
            for start in range(len(pieces)):
                self._by_name.setdefault(".".join(pieces[start:]), module)
            self._by_name[module.dotted] = module

    def resolve(self, module: Module, node: ast.expr) -> str | None:
        """Fully qualified name of an expression like ``a.b.c``, or None."""
        parts: list[str] = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        if not isinstance(node, ast.Name):
            return None
        head = module.names.get(node.id, node.id)
        return self._follow(".".join([head, *reversed(parts)]))

    def _follow(self, dotted: str) -> str:
        """Chase re-exports such as ``clock.now`` to ``time.monotonic``."""
        for _ in range(_MAX_HOPS):
            target = self._step(dotted)
            if target is None or target == dotted:
                break
            dotted = target
        return dotted

    def _step(self, dotted: str) -> str | None:
        parts = dotted.split(".")
        for cut in range(len(parts) - 1, 0, -1):
            module = self._by_name.get(".".join(parts[:cut]))
            if module is not None and parts[cut] in module.names:
                return ".".join([module.names[parts[cut]], *parts[cut + 1 :]])
        return None


def _bind_names(module: Module) -> None:
    """Collect import aliases and ``name = dotted.name`` assignments, at any depth."""
    for node in ast.walk(module.tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.asname or alias.name.split(".")[0]
                module.names.setdefault(name, alias.name if alias.asname else name)
        elif isinstance(node, ast.ImportFrom):
            source = _import_source(module, node)
            for alias in node.names:
                if alias.name != "*":
                    # The first binding wins: fallbacks in `except ImportError` come later.
                    module.names.setdefault(alias.asname or alias.name, f"{source}.{alias.name}")
    for node in ast.walk(module.tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            value = _dotted(node.value)
            if isinstance(target, ast.Name) and value and target.id != value.split(".")[0]:
                head, _, rest = value.partition(".")
                if head in module.names:
                    full = module.names[head] + (f".{rest}" if rest else "")
                    module.names.setdefault(target.id, full)


def _import_source(module: Module, node: ast.ImportFrom) -> str:
    if not node.level:
        return node.module or ""
    package = module.dotted.split(".") if module.dotted else []
    drop = node.level - 1 if module.is_package else node.level
    base = package[: len(package) - drop] if drop else package
    return ".".join([*base, *([node.module] if node.module else [])])


def _dotted(node: ast.expr) -> str | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    return ".".join([node.id, *reversed(parts)]) if isinstance(node, ast.Name) else None
