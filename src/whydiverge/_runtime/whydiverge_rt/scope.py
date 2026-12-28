"""Decides which source files belong to the program under test."""

from __future__ import annotations

import os
import sys

from whydiverge_rt import TYPE_CHECKING, originals

if TYPE_CHECKING:
    from types import FrameType

COMMAND = "<string>"  # file name of the code in ``python -c``
_LIBRARY_DIRS = ("site-packages", "dist-packages")
_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _norm(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


class Scope:
    """Files under the roots are in scope, except installed packages and the stdlib."""

    def __init__(self, roots: list[str], include: list[str]) -> None:
        self._roots = [_norm(root) for root in roots]
        self._include = include
        self._stdlib = _norm(os.path.dirname(os.__file__))
        self._cache: dict[str, str | None] = {}

    def name(self, filename: str) -> str | None:
        """Return the stable display name of a file, or None when out of scope."""
        try:
            return self._cache[filename]
        except KeyError:
            result = self._cache[filename] = self._resolve(filename)
            return result

    def _resolve(self, filename: str) -> str | None:
        if filename.startswith("<"):
            is_command = filename == COMMAND and getattr(sys, "argv", [""])[:1] == ["-c"]
            return filename if is_command else None
        path = _norm(filename)
        if path.startswith(_norm(_HERE) + os.sep):
            return None
        parts = path.replace("\\", "/").split("/")
        for library in _LIBRARY_DIRS:
            if library in parts:
                inside = parts[parts.index(library) + 1 :]
                package = inside[0].removesuffix(".py") if inside else ""
                return "/".join(inside) if package in self._include else None
        if path.startswith(self._stdlib + os.sep):
            return None
        for root in self._roots:
            if path.startswith(root + os.sep):
                shown = os.path.abspath(filename)[len(root) + 1 :]
                return shown.replace("\\", "/")
        return None

    def frame_name(self, frame: FrameType) -> str | None:
        """Like :meth:`name`, for running code. Tells ``python -c`` from generated code.

        Libraries, for example ``dataclasses``, also call what they compile ``<string>``.
        """
        name = self.name(frame.f_code.co_filename)
        generated = name == COMMAND and frame.f_globals.get("__name__") != "__main__"
        return None if generated else name

    def call_site(self, depth: int = 2) -> tuple[str, str]:
        """Find the closest in-scope caller.

        Returns ``(site, via)``: the site as ``file:line`` (or an empty string)
        and the library function between that site and the source, if any.
        """
        frame: FrameType | None = originals.getframe(depth)
        via = ""
        while frame is not None:
            name = self.frame_name(frame)
            if name is not None:
                return f"{name}:{frame.f_lineno}", via
            if not via and _HERE not in frame.f_code.co_filename:
                module = frame.f_globals.get("__name__", "?")
                if module != "random":  # who asked is more useful than the generator itself
                    via = f"{module}.{frame.f_code.co_name}"
            frame = frame.f_back
        return "", via
