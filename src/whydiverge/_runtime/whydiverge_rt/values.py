"""Short, safe text for runtime values.

Never calls code from the traced program: only exact built-in types are shown,
anything else is reduced to its type name.
"""

from __future__ import annotations

import sys
import zlib

from whydiverge_rt import TYPE_CHECKING

if TYPE_CHECKING:
    from types import CodeType, FrameType
    from typing import Any

_SCALARS = (int, float, complex, bool, type(None), bytes, str)
_MAX_TEXT = 80
_MAX_ITEMS = 16
_PLAIN = 10**18
_OWN_REFERENCES = 4
_COPIES_LOCALS = sys.version_info < (3, 13)
_FUNCTION = 1  # CO_OPTIMIZED: local variables do not live in a dict of the program


def _clip(text: str) -> str:
    if len(text) <= _MAX_TEXT:
        return text
    checksum = zlib.crc32(text.encode("utf-8", "surrogatepass"))
    return f"{text[:_MAX_TEXT]}...(len {len(text)}, crc {checksum:08x})"


def _scalar(value: Any) -> str:
    text = repr(value)
    if " at 0x" not in text:
        return text
    import re  # noqa: PLC0415 - rarely needed, and importing it slows every run

    return re.sub(r"\bat 0x[0-9A-Fa-f]+", "at 0x?", text)


def _summary(value: Any, depth: int) -> str:
    kind = type(value)
    if kind in _SCALARS:
        return _scalar(value)
    if depth >= 3:
        return f"<{kind.__name__}>"
    try:
        if kind in (list, tuple):
            body = ", ".join(_summary(item, depth + 1) for item in value[:_MAX_ITEMS])
        elif kind in (set, frozenset):
            # Equal sets are equal values, whatever order they iterate in.
            body = ", ".join(sorted(_summary(item, depth + 1) for item in list(value)))
        elif kind is dict:
            items = list(value.items())[:_MAX_ITEMS]
            body = ", ".join(
                f"{_summary(key, depth + 1)}: {_summary(item, depth + 1)}" for key, item in items
            )
        else:
            return f"<{kind.__module__}.{kind.__qualname__}>"
    except RuntimeError:  # the container changed size in another thread
        return f"<{kind.__name__} changing>"
    return f"{kind.__name__}[{len(value)}]({body})"


def summarise(value: Any) -> str:
    """Describe a value in at most about 110 characters."""
    if type(value) is int and -_PLAIN < value < _PLAIN:
        return str(value)
    return _clip(_summary(value, 0))


def names_by_line(code: CodeType) -> dict[int, tuple[str, ...]]:
    """Variables that each line reads or writes, in a fixed order."""
    import dis  # noqa: PLC0415 - only needed when values are recorded

    found: dict[int, set[str]] = {}
    for instruction in dis.get_instructions(code):
        line = instruction.positions.lineno if instruction.positions else None
        if line is None or not instruction.opname.startswith(("LOAD_", "STORE_", "DELETE_")):
            continue
        value = instruction.argval
        names = value if isinstance(value, tuple) else (value,)
        found.setdefault(line, set()).update(name for name in names if isinstance(name, str))
    return {line: tuple(sorted(names)) for line, names in found.items()}


def changed_locals(
    frame: FrameType, seen: dict[str, tuple[Any, str]], names: tuple[str, ...] | None = None
) -> dict[str, str]:
    """Return locals whose summary changed since the last call, updating ``seen``.

    ``names`` limits this to variables that the line used. Otherwise a list that
    another thread fills would be blamed on whatever line happened to run.
    """
    changes: dict[str, str] = {}
    variables = frame.f_locals
    for name in list(variables) if names is None else names:
        if name not in variables or name.startswith("__"):
            continue
        value = variables[name]
        previous = seen.get(name)
        if previous is not None and previous[0] is value and type(value) in _SCALARS:
            continue
        text = summarise(value)
        if previous is None or previous[1] != text:
            changes[name] = text
        seen[name] = (value if type(value) in _SCALARS else None, text)
    if _COPIES_LOCALS:
        value = None
        _forget(frame, variables)
    return changes


def _forget(frame: FrameType, variables: Any) -> None:
    """Empty the copy that Python 3.12 keeps, or ``del x`` would not free the object.

    Three references are the frame, the caller and this function's argument, plus the
    one that ``getrefcount`` makes. More of them mean that the program called
    ``locals()`` and holds the same dict.
    """
    if frame.f_code.co_flags & _FUNCTION and sys.getrefcount(variables) <= _OWN_REFERENCES:
        variables.clear()
