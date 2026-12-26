"""Like :mod:`whydiverge_rt.tracer`, and also records changed local variables."""

from __future__ import annotations

import sys

from whydiverge_rt import TYPE_CHECKING, originals
from whydiverge_rt.tracer import RESUME, RETURN, START, UNWIND, YIELD, Tracer
from whydiverge_rt.values import changed_locals, names_by_line, summarise
from whydiverge_rt.writer import CHUNK, KIND_SHIFT, STREAM_SHIFT

if TYPE_CHECKING:
    from types import CodeType, FrameType
    from typing import Any

    from whydiverge_rt.tracer import Handler


class ValueTracer(Tracer):
    """A stack entry is ``(code, base bits, [seen locals, last line, is first line])``."""

    _names: dict[int, dict[int, tuple[str, ...]]]

    def _used(self, code: CodeType, state: list[Any]) -> tuple[str, ...] | None:
        """Variables of the line that just ran. None, meaning all, for the arguments."""
        if state[2]:
            state[2] = False
            return None
        key = originals.real_id(code)
        names = self._names.get(key)
        if names is None:
            names = self._names[key] = names_by_line(code)
        return names.get(state[1], ())

    def _emit(self, event: int, payload: dict[str, Any] | None = None) -> None:
        buffer = self._writer.buffer
        buffer.append(event if payload is None else [event, payload])
        if len(buffer) >= CHUNK:
            self._writer.maybe_flush()

    def _enter(self, kind: int, code: CodeType, frame: FrameType) -> Any:
        bits = self._register(code)
        if bits < 0:
            return sys.monitoring.DISABLE
        line = (frame.f_lineno if kind == RESUME else code.co_firstlineno) or 0
        base = (self._streams.current() << STREAM_SHIFT) | bits
        self._streams.local.stack.append((code, base, [{}, line, kind == START]))
        self._emit(base | (kind << KIND_SHIFT) | line)
        return None

    def _line(self, code: CodeType, line: int) -> Any:
        stack = self._streams.local.stack
        if not stack or stack[-1][0] is not code:
            return sys.monitoring.DISABLE if self._register(code) < 0 else None
        _, base, state = stack[-1]
        changes = changed_locals(originals.getframe(1), state[0], self._used(code, state))
        blamed, state[1] = state[1], line
        self._emit(base | line, {"l": blamed, "d": changes} if changes else None)
        return None

    def _leave(self, kind: int, code: CodeType, frame: FrameType, value: Any) -> Any:
        stack = self._streams.local.stack
        if not stack or stack[-1][0] is not code:
            foreign = kind != UNWIND and self._register(code) < 0
            return sys.monitoring.DISABLE if foreign else None
        _, base, state = stack.pop()
        changes = changed_locals(frame, state[0], self._used(code, state))
        if kind != UNWIND:
            changes["return"] = summarise(value)
        payload = {"l": state[1], "d": changes} if changes else None
        self._emit(base | (kind << KIND_SHIFT) | code.co_firstlineno, payload)
        return None

    def _handlers(self) -> dict[str, Handler]:
        self._names = {}
        getframe, enter, leave = originals.getframe, self._enter, self._leave
        return {
            "PY_START": lambda code, _: enter(START, code, getframe(1)),
            "PY_RESUME": lambda code, _: enter(RESUME, code, getframe(1)),
            "PY_THROW": lambda code, _, __: enter(RESUME, code, getframe(1)) and None,
            "LINE": self._line,
            "PY_RETURN": lambda code, _, value: leave(RETURN, code, getframe(1), value),
            "PY_YIELD": lambda code, _, value: leave(YIELD, code, getframe(1), value),
            "PY_UNWIND": lambda code, _, __: leave(UNWIND, code, getframe(1), None),
        }
