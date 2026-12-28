"""Records function, line and return events with ``sys.monitoring``.

The handlers are closures over local names and not methods. They run on every
line of the program, so each attribute lookup they save counts.

While the program has only one stream, a line in the same function as the event
before it is written as its bare line number. See ``writer.py``.
"""

from __future__ import annotations

import sys

from whydiverge_rt import TYPE_CHECKING, originals
from whydiverge_rt.scope import COMMAND, Scope
from whydiverge_rt.streams import Streams
from whydiverge_rt.writer import CHUNK, CODE_SHIFT, EVENT_MASK, KIND_SHIFT, STREAM_SHIFT, Writer

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import CodeType, FrameType
    from typing import Any

    Handler = Callable[..., Any]

LINE, START, RETURN, YIELD, RESUME, UNWIND = range(6)
_TOOL_NAME = "whydiverge"


class Tracer:
    """One instance per process. Records the control flow only."""

    def __init__(self, scope: Scope, streams: Streams, writer: Writer) -> None:
        self._scope = scope
        self._streams = streams
        self._writer = writer
        self._known: dict[int, int] = {}
        self._keep: list[CodeType | None] = [None]  # numbers start at 1
        self._lock = originals.allocate_lock()

    def _register(self, code: CodeType) -> int:
        """Return the base bits of a code object, or -1 when it is out of scope."""
        key = originals.real_id(code)
        with self._lock:
            known = self._known.get(key)
            if known is not None:
                return known
            name = self._scope.name(code.co_filename)
            if name == COMMAND:
                frame: FrameType | None = originals.getframe(1)
                while frame is not None and frame.f_code is not code:
                    frame = frame.f_back  # skip the handlers
                name = frame and self._scope.frame_name(frame)
            if name is None:
                return -1
            index = len(self._keep)
            self._writer.add_code(index, name, code.co_qualname, code.co_firstlineno)
            # Holding the code object keeps its id from being reused.
            self._keep.append(code)
            self._known[key] = index << CODE_SHIFT
            return index << CODE_SHIFT

    def _handlers(self) -> dict[str, Handler]:  # noqa: PLR0915 - closures that share their state
        """Handlers by event name. A stack entry is ``(code, base bits)``."""
        latest: CodeType | None = None  # code of the last event, None when it has to be repeated
        disable = sys.monitoring.DISABLE
        known, register, real_id = self._known, self._register, originals.real_id
        local, current = self._streams.local, self._streams.current
        buffer, flush = self._writer.buffer, self._writer.maybe_flush
        append, getframe, flush_all = buffer.append, originals.getframe, self._writer.flush_all

        def enter(code: CodeType, kind: int, line: int) -> Any:
            nonlocal latest
            bits = known.get(real_id(code))
            if bits is None:
                bits = register(code)
                if bits < 0:
                    return disable
            base = (current() << STREAM_SHIFT) | bits
            local.stack.append((code, base))
            append(base | kind | line)
            latest = code
            if len(buffer) >= CHUNK:
                latest = None
                flush()
            return None

        def start(code: CodeType, _offset: int) -> Any:
            return enter(code, START << KIND_SHIFT, code.co_firstlineno)

        def resume(code: CodeType, _offset: int) -> Any:
            return enter(code, RESUME << KIND_SHIFT, getframe(1).f_lineno or 0)

        def throw(code: CodeType, _offset: int, _error: BaseException) -> None:
            enter(code, RESUME << KIND_SHIFT, getframe(1).f_lineno or 0)

        def line(code: CodeType, number: int) -> Any:
            """For programs with several threads or tasks."""
            stack = local.stack
            if stack:
                running, base = stack[-1]
                if running is code:
                    append(base | number)
                    if len(buffer) >= CHUNK:
                        flush()
                    return None
            # Either foreign code, or a frame that was entered before tracing began.
            return disable if register(code) < 0 else None

        def line_of_only_stream(code: CodeType, number: int) -> Any:
            nonlocal latest
            if code is latest:
                append(number)
                if len(buffer) >= CHUNK:
                    latest = None
                    flush_all()
                return None
            result = line(code, number)
            stack = local.stack
            latest = code if buffer and stack and stack[-1][0] is code else None
            return result

        def several_streams() -> None:
            flush_all()
            sys.monitoring.register_callback(self._tool, sys.monitoring.events.LINE, line)

        self._streams.when_several = several_streams

        def leave(kind: int) -> Handler:
            shifted = kind << KIND_SHIFT

            def handler(code: CodeType, _offset: int, _value: Any) -> Any:
                nonlocal latest
                latest = None
                stack = local.stack
                if stack and stack[-1][0] is code:
                    append(stack.pop()[1] | shifted | code.co_firstlineno)
                    return None
                foreign = kind != UNWIND and register(code) < 0
                return disable if foreign else None  # unwind events cannot be disabled

            return handler

        return {
            "PY_START": start,
            "PY_RESUME": resume,
            "PY_THROW": throw,
            "LINE": line_of_only_stream,
            "PY_RETURN": leave(RETURN),
            "PY_YIELD": leave(YIELD),
            "PY_UNWIND": leave(UNWIND),
        }

    def install(self) -> None:
        """Start receiving events. Fails if every tool id is taken."""
        monitoring = sys.monitoring
        for tool in (4, 3, 5, 2):
            if monitoring.get_tool(tool) is None:
                break
        else:
            raise RuntimeError("no free sys.monitoring tool id")
        monitoring.use_tool_id(tool, _TOOL_NAME)
        self._tool = tool
        mask = 0
        for name, handler in self._handlers().items():
            event = getattr(monitoring.events, name)
            monitoring.register_callback(tool, event, handler)
            mask |= event
        monitoring.set_events(tool, mask)

    def stop(self) -> None:
        """Stop receiving events."""
        sys.monitoring.set_events(self._tool, 0)

    def after_fork(self) -> None:
        """Move the frames that this process inherited to its own main stream."""
        self._lock = originals.allocate_lock()
        stack = self._streams.local.stack
        stack[:] = [(code, base & EVENT_MASK, *rest) for code, base, *rest in stack]
        self._streams.when_several()
