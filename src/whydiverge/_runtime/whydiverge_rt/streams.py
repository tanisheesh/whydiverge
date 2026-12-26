"""Logical identities for threads and asyncio tasks.

A stream is named by its parent, the line that created it, and how many
siblings that line had already created. Operating system thread ids are never
used, because they differ between runs.
"""

from __future__ import annotations

import _thread
import sys
import weakref

from whydiverge_rt import TYPE_CHECKING, originals
from whydiverge_rt.scope import Scope
from whydiverge_rt.writer import Writer

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

MAIN = "main"


class ThreadState(_thread._local):
    """Per-thread data. ``base`` is the stream of the thread itself."""

    base: int = -1
    offset: float = 0.0
    stack: list[Any] = []  # noqa: RUF012 - seen only by handlers that run during __init__

    def __init__(self) -> None:
        self.stack = []


class Streams:
    """Creates and looks up streams."""

    def __init__(self, scope: Scope, writer: Writer) -> None:
        self.local = ThreadState()
        self._scope = scope
        self._writer = writer
        self._uses_asyncio = "_asyncio" in sys.modules
        self.when_several: Callable[[], None] = lambda: None
        """Called when the program stops having only one stream."""
        self.reset()

    def reset(self) -> None:
        """Start with this thread as the only one, also in a forked process."""
        self._lock = originals.allocate_lock()
        self._ordinals: dict[tuple[int, str], int] = {}
        self._tasks: weakref.WeakKeyDictionary[Any, int] = weakref.WeakKeyDictionary()
        self.names: list[str] = []
        self.open: set[int] = set()
        self.local.base = self._add(MAIN)

    def _add(self, name: str) -> int:
        index = len(self.names)
        self.names.append(name)
        self._writer.add_stream(index, name)
        self.open.add(index)
        if index == 1:
            self.when_several()
        return index

    def child(self, kind: str, known_site: str = "") -> int:
        """Create a stream whose parent is the current one."""
        name = self.next_name(kind, known_site)
        with self._lock:
            return self._add(name)

    def next_name(self, kind: str, known_site: str = "") -> str:
        """Name for something that the current stream is about to start."""
        parent = self.current()
        site, via = (known_site, "") if known_site else self._scope.call_site(3)
        with self._lock:
            key = (parent, f"{kind}@{site or via or '?'}")
            ordinal = self._ordinals.get(key, 0)
            self._ordinals[key] = ordinal + 1
            return f"{self.names[parent]}/{key[1]}#{ordinal}"

    def current(self) -> int:
        """Return the stream that is running on this thread."""
        local = self.local
        if local.base < 0:
            with self._lock:
                ordinal = self._ordinals.get((-1, "foreign"), 0)
                self._ordinals[(-1, "foreign")] = ordinal + 1
                local.base = self._add(f"foreign-thread#{ordinal}")
        if not self._uses_asyncio:
            return local.base
        asyncio_core = sys.modules.get("_asyncio")
        if asyncio_core is None:
            return local.base
        loop = asyncio_core._get_running_loop()
        if loop is None:
            return local.base
        task = asyncio_core.current_task(loop)
        if task is None:
            return local.base
        return self._task(task)

    def _task(self, task: Any) -> int:
        index = self._tasks.get(task)
        if index is None:  # created by a loop that does not use BaseEventLoop.create_task
            with self._lock:
                name = f"task:{getattr(task.get_coro(), '__qualname__', '?')}"
                ordinal = self._ordinals.get((-2, name), 0)
                self._ordinals[(-2, name)] = ordinal + 1
                index = self._add(f"{name}#{ordinal}")
            self._tasks[task] = index
        return index

    def bind_task(self, task: Any, index: int) -> None:
        """Give a freshly created task its stream."""
        self._tasks[task] = index
        task.add_done_callback(lambda _: self.open.discard(index))

    def patch_asyncio(self, module: Any) -> None:
        """Name tasks when the event loop creates them."""
        self._uses_asyncio = True
        original = module.BaseEventLoop.create_task
        streams = self

        def create_task(loop: Any, coro: Any, **options: Any) -> Any:
            name = getattr(coro, "__qualname__", "?")
            index = streams.child(f"task:{name}")
            task = original(loop, coro, **options)
            streams.bind_task(task, index)
            return task

        module.BaseEventLoop.create_task = create_task
