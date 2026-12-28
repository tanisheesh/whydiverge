"""Shows C code the real types while it is being loaded.

An extension module that is built on ``datetime.datetime``, as those of pandas are,
takes the type from the module when it is imported. It has to be the C type: on
top of a Python class, C code calls itself without end when an object is freed.
"""

from __future__ import annotations

import importlib.machinery

from whydiverge_rt import TYPE_CHECKING, originals

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any


def rebind(namespace: dict[str, Any], original: Any, replacement: Any) -> None:
    """Replace an object under every name it has in ``namespace``."""
    for key, value in list(namespace.items()):
        if value is original:
            namespace[key] = replacement


class StandIns:
    """Python classes that take the place of C types, except for C code."""

    def __init__(self) -> None:
        self._types: list[tuple[Any, str, Any, Any]] = []
        self._loading: set[int] = set()

    def install(self) -> None:
        """Watch the loader of extension modules."""
        loader: Any = importlib.machinery.ExtensionFileLoader
        create, execute = loader.create_module, loader.exec_module

        def create_module(self_: Any, spec: Any) -> Any:
            # Old modules do all of their work here, and new ones in the next step.
            module = self.call(True, create, self_, spec)
            self._cover(module)
            return module

        def exec_module(self_: Any, module: Any) -> None:
            self.call(True, execute, self_, module)
            self._cover(module)

        loader.create_module, loader.exec_module = create_module, exec_module

    def add(self, module: Any, name: str, real: Any, stand_in: Any) -> None:
        """Register a type that has just been replaced in ``module``."""
        self._types.append((module, name, real, stand_in))

    @property
    def loading(self) -> bool:
        """Is this thread loading an extension module?"""
        return originals.get_ident() in self._loading

    def call(self, extension: bool, function: Callable[..., Any], *args: Any) -> Any:
        """Load a module. Python modules that C code imports get the stand-ins again."""
        before = self.loading
        self._switch(extension)
        try:
            return function(*args)
        finally:
            self._switch(before)

    def _switch(self, extension: bool) -> None:
        thread = originals.get_ident()
        if extension:
            self._loading.add(thread)
        else:
            self._loading.discard(thread)
        for module, name, real, stand_in in self._types:
            old, new = (stand_in, real) if self._loading else (real, stand_in)
            # A class that the program put there itself stays.
            if module.__dict__.get(name) is old:
                setattr(module, name, new)

    def _cover(self, module: Any) -> None:
        """Names that the module looks up later get the stand-ins."""
        namespace = getattr(module, "__dict__", None)
        if isinstance(namespace, dict):
            for _, _, real, stand_in in self._types:
                rebind(namespace, real, stand_in)
