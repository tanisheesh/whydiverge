"""Records function, line and return events with ``sys.monitoring``."""

from __future__ import annotations

import sys

from whydiverge_rt import originals
from whydiverge_rt.scope import Scope
from whydiverge_rt.streams import Streams
from whydiverge_rt.values import changed_locals, names_by_line, summarise
from whydiverge_rt.writer import CHUNK, CODE_SHIFT, KIND_SHIFT, STREAM_SHIFT, Writer

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Callable
    from types import CodeType
    from typing import Any

LINE, START, RETURN, YIELD, RESUME, UNWIND = range(6)
_TOOL_NAME = "whydiverge"


class Tracer:
    """One instance per process. ``values`` adds changed local variables."""

    def __init__(self, scope: Scope, streams: Streams, writer: Writer, *, values: bool) -> None:
        self._scope = scope
        self._streams = streams
        self._writer = writer
        self._values = values
        self._known: dict[int, int] = {}
        self._keep: list[CodeType] = []
        self._names: dict[int, dict[int, frozenset[str]]] = {}
        self._lock = originals.allocate_lock()

    def _register(self, code: CodeType) -> int:
        """Return the base bits of a code object, or -1 when it is out of scope."""
        key = originals.real_id(code)
        with self._lock:
            known = self._known.get(key)
            if known is not None:
                return known
            name = self._scope.name(code.co_filename)
            if name is None:
                bits = -1
            else:
                index = len(self._keep)
                self._writer.add_code(index, name, code.co_qualname, code.co_firstlineno)
                bits = index << CODE_SHIFT
            if bits >= 0:
                # Holding the code object keeps its id from being reused.
                self._keep.append(code)
                self._known[key] = bits
            return bits

    def _emit(self, stream: int, event: int, payload: dict[str, Any] | None = None) -> None:
        buffer = self._writer.buffer
        packed = (stream << STREAM_SHIFT) | event
        buffer.append(packed if payload is None else [packed, payload])
        if len(buffer) >= CHUNK:
            self._writer.maybe_flush()

    def _used(self, code: CodeType, entry: list[Any]) -> frozenset[str] | None:
        """Variables of the line that just ran. None, meaning all, for the arguments."""
        if entry[3]:
            entry[3] = False
            return None
        key = originals.real_id(code)
        names = self._names.get(key)
        if names is None:
            names = self._names[key] = names_by_line(code)
        return names.get(entry[2], frozenset())

    def _delta(self, entry: list[Any], line: int) -> dict[str, Any] | None:
        """Changed locals of the traced frame, blamed on the line that just ran."""
        frame = originals.getframe(2)
        changes = changed_locals(frame, entry[1], self._used(frame.f_code, entry))
        blamed, entry[2] = entry[2], line
        return {"l": blamed, "d": changes} if changes else None

    def _enter(self, kind: int, code: CodeType) -> Any:
        bits = self._known.get(originals.real_id(code))
        if bits is None:
            bits = self._register(code)
        if bits < 0:
            return False
        line = originals.getframe(2).f_lineno if kind == RESUME else code.co_firstlineno
        stream = self._streams.current()
        self._streams.local.stack.append([stream, {}, line, kind == START])
        self._emit(stream, bits | (kind << KIND_SHIFT) | (line or 0))
        return True

    def on_start(self, code: CodeType, _offset: int) -> Any:
        return None if self._enter(START, code) else sys.monitoring.DISABLE

    def on_resume(self, code: CodeType, _offset: int) -> Any:
        return None if self._enter(RESUME, code) else sys.monitoring.DISABLE

    def on_throw(self, code: CodeType, _offset: int, _error: BaseException) -> Any:
        self._enter(RESUME, code)

    def on_line(self, code: CodeType, line: int) -> Any:
        bits = self._known.get(originals.real_id(code))
        if bits is None:
            return sys.monitoring.DISABLE if self._register(code) < 0 else None
        stack = self._streams.local.stack
        if not stack:
            return None
        entry = stack[-1]
        payload = self._delta(entry, line) if self._values else None
        self._emit(entry[0], bits | line, payload)
        return None

    def _leave(self, kind: int, code: CodeType, value: Any, *, returned: bool) -> Any:
        bits = self._known.get(originals.real_id(code))
        stack = self._streams.local.stack
        if bits is None or not stack:
            return False
        entry = stack.pop()
        payload = None
        if self._values:
            changes = changed_locals(originals.getframe(2), entry[1], self._used(code, entry))
            if returned:
                changes["return"] = summarise(value)
            payload = {"l": entry[2], "d": changes} if changes else None
        self._emit(entry[0], bits | (kind << KIND_SHIFT) | code.co_firstlineno, payload)
        return True

    def on_return(self, code: CodeType, _offset: int, value: Any) -> Any:
        if self._leave(RETURN, code, value, returned=True):
            return None
        return self._disable_if_foreign(code)

    def on_yield(self, code: CodeType, _offset: int, value: Any) -> Any:
        if self._leave(YIELD, code, value, returned=True):
            return None
        return self._disable_if_foreign(code)

    def on_unwind(self, code: CodeType, _offset: int, _error: BaseException) -> Any:
        self._leave(UNWIND, code, None, returned=False)

    def _disable_if_foreign(self, code: CodeType) -> Any:
        return sys.monitoring.DISABLE if self._register(code) < 0 else None

    def install(self) -> None:
        """Start receiving events. Fails if every tool id is taken."""
        monitoring = sys.monitoring
        events = monitoring.events
        for tool in (4, 3, 5, 2):
            if monitoring.get_tool(tool) is None:
                break
        else:
            raise RuntimeError("no free sys.monitoring tool id")
        monitoring.use_tool_id(tool, _TOOL_NAME)
        handlers: dict[int, Callable[..., Any]] = {
            events.PY_START: self.on_start,
            events.PY_RESUME: self.on_resume,
            events.PY_THROW: self.on_throw,
            events.LINE: self.on_line,
            events.PY_RETURN: self.on_return,
            events.PY_YIELD: self.on_yield,
            events.PY_UNWIND: self.on_unwind,
        }
        mask = 0
        for event, handler in handlers.items():
            monitoring.register_callback(tool, event, handler)
            mask |= event
        monitoring.set_events(tool, mask)
        self._tool = tool

    def stop(self) -> None:
        """Stop receiving events."""
        sys.monitoring.set_events(self._tool, 0)
