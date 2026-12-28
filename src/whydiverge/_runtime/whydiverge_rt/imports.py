"""Runs a patch right after a module has been imported, before anyone else sees it."""

from __future__ import annotations

import importlib.machinery
import sys

from whydiverge_rt import TYPE_CHECKING
from whydiverge_rt.extensions import StandIns, rebind

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from types import ModuleType
    from typing import Any

    Patch = Callable[[Any], None]


class _PatchingLoader:
    """Delegates to the real loader, then applies the patch."""

    def __init__(self, loader: Any, patch: Patch | None, stand_ins: StandIns) -> None:
        self._loader = loader
        self._patch = patch
        self._stand_ins = stand_ins

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> ModuleType | None:
        created: ModuleType | None = self._loader.create_module(spec)
        return created

    def exec_module(self, module: ModuleType) -> None:
        spec = module.__spec__
        if spec is not None:
            spec.loader = self._loader
        module.__loader__ = self._loader
        self._stand_ins.call(False, self._loader.exec_module, module)
        if self._patch is not None:
            self._patch(module)


class PostImport:
    """A meta path finder that knows a few module names."""

    def __init__(self) -> None:
        self._patches: dict[str, Patch] = {}
        self.stand_ins = StandIns()

    def install(self) -> None:
        """Put the finder in front of the others."""
        sys.meta_path.insert(0, self)
        self.stand_ins.install()

    def when_imported(self, name: str, patch: Patch) -> None:
        """Apply ``patch`` now if the module is loaded, or later when it is."""
        module = sys.modules.get(name)
        if module is not None:
            patch(module)
        else:
            self._patches[name] = patch

    def find_spec(
        self, name: str, path: Sequence[str] | None = None, target: ModuleType | None = None
    ) -> importlib.machinery.ModuleSpec | None:
        patch = self._patches.pop(name, None)
        if patch is None and not self.stand_ins.loading:
            return None
        for finder in sys.meta_path:
            if finder is self:
                continue
            spec = finder.find_spec(name, path, target)
            if spec is not None:
                if spec.loader is not None:
                    loader = _PatchingLoader(spec.loader, patch, self.stand_ins)
                    spec.loader = loader  # type: ignore[assignment]
                return spec
        return None


class BuiltinLike:
    """Calls a function, but is not a descriptor.

    Built-in functions do not turn into methods when a class stores them, for
    example ``logging.Formatter.converter = time.localtime``. Plain Python
    functions do, so every replacement for a built-in goes through this class.
    """

    __slots__ = ("__name__", "_function")

    def __init__(self, name: str, function: Callable[..., Any]) -> None:
        self.__name__ = name
        self._function = function

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self._function(*args, **kwargs)

    def __repr__(self) -> str:
        return f"<built-in function {self.__name__}>"


_IMPORT_MACHINERY = {"nt", "posix", "_frozen_importlib", "_frozen_importlib_external"}


def replace_everywhere(original: Any, replacement: Any) -> None:
    """Rebind names in loaded modules that were imported with ``from x import y``."""
    for module in list(sys.modules.values()):
        namespace = getattr(module, "__dict__", None)
        if not isinstance(namespace, dict):
            continue
        name = namespace.get("__name__", "")
        if name in _IMPORT_MACHINERY or str(name).startswith("whydiverge_rt"):
            continue
        rebind(namespace, original, replacement)
