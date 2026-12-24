"""Names threads, and serialises them when the ``threads`` control is on."""

from __future__ import annotations

import threading

from whydiverge_rt import originals
from whydiverge_rt.coop_locks import make_lock_types
from whydiverge_rt.imports import BuiltinLike, PostImport, replace_everywhere
from whydiverge_rt.scheduler import Scheduler, Worker
from whydiverge_rt.scope import Scope
from whydiverge_rt.streams import Streams
from whydiverge_rt.vclock import VirtualClock

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Callable
    from types import FrameType
    from typing import Any

_LOCK_NAMES = ("Lock", "_allocate_lock")
_RLOCK_NAMES = ("RLock", "_CRLock", "_PyRLock")


def _creation_site(thread: object, scope: Scope) -> str:
    """The line that created the thread object, seen from outside its constructor."""
    frame: FrameType | None = originals.getframe(2)
    while frame is not None:
        name = scope.name(frame.f_code.co_filename)
        inside = frame.f_code.co_name == "__init__" and frame.f_locals.get("self") is thread
        if name is not None and not inside:
            return f"{name}:{frame.f_lineno}"
        frame = frame.f_back
    return ""


def install_streams(
    streams: Streams, scope: Scope, clock: VirtualClock, count_thread: Callable[[], None]
) -> None:
    """Give each ``threading.Thread`` a logical stream and a clock offset."""
    real_init: Any = threading.Thread.__init__
    real_start: Any = threading.Thread.start
    real_bootstrap: Any = threading.Thread._bootstrap  # type: ignore[attr-defined]
    real_join: Any = threading.Thread.join

    def init(self: Any, *args: Any, **kwargs: Any) -> None:
        self._wd_site = _creation_site(self, scope)
        real_init(self, *args, **kwargs)

    def start(self: Any) -> None:
        self._wd_stream = streams.child("thread", getattr(self, "_wd_site", ""))
        self._wd_offset = clock.now()
        count_thread()
        real_start(self)

    def bootstrap(self: Any) -> None:
        streams.local.base = self._wd_stream
        clock.inherit(self._wd_offset)
        try:
            real_bootstrap(self)
        finally:
            self._wd_offset = streams.local.offset
            streams.open.discard(self._wd_stream)

    def join(self: Any, timeout: float | None = None) -> None:
        real_join(self, timeout)
        if self.is_alive():
            clock.advance(timeout or 0.0)
        else:
            clock.merge(getattr(self, "_wd_offset", 0.0))

    cls: Any = threading.Thread
    cls.__init__, cls.start, cls._bootstrap, cls.join = init, start, bootstrap, join


def install_serialisation(scheduler: Scheduler, hooks: PostImport) -> None:
    """Replace locks, thread start, join and sleep with cooperative versions."""
    lock, rlock = make_lock_types(scheduler)
    for names, replacement in ((_LOCK_NAMES, lock), (_RLOCK_NAMES, rlock)):
        for name in names:
            if hasattr(threading, name):
                setattr(threading, name, replacement)

    cls: Any = threading.Thread
    named_start, named_bootstrap = cls.start, cls._bootstrap

    def start(self: Any) -> None:
        self._wd_worker = scheduler.new_worker()
        try:
            named_start(self)
        except BaseException:
            self._wd_worker.done = True
            raise

    def bootstrap(self: Any) -> None:
        worker: Worker = self._wd_worker
        scheduler.enter(worker)
        try:
            named_bootstrap(self)
        finally:
            scheduler.leave(worker)

    def join(self: Any, timeout: float | None = None) -> None:
        if not self._started.is_set():
            raise RuntimeError("cannot join thread before it is started")
        if self is threading.current_thread():
            raise RuntimeError("cannot join current thread")
        worker = getattr(self, "_wd_worker", None)
        if worker is not None:
            scheduler.block(lambda: worker.done, timeout)

    def is_alive(self: Any) -> bool:
        worker = getattr(self, "_wd_worker", None)
        if worker is None:
            return self is threading.main_thread()
        return bool(self._started.is_set() and not worker.done)

    cls.start, cls._bootstrap, cls.join, cls.is_alive = start, bootstrap, join, is_alive

    def sleep(seconds: float) -> None:
        if seconds < 0:
            raise ValueError("sleep length must be non-negative")
        scheduler.block(None, float(seconds) or None)

    _patch_sleep(sleep)
    hooks.when_imported("queue", _use_python_simple_queue)
    _join_all_at_exit(scheduler)


def _patch_sleep(sleep: Callable[[float], None]) -> None:
    import time  # noqa: PLC0415 - the patched module, read at install time

    replacement: Any = BuiltinLike("sleep", sleep)
    time.sleep = replacement
    replace_everywhere(originals.sleep, replacement)


def _use_python_simple_queue(module: Any) -> None:
    """The C version blocks inside C, where the baton cannot be passed on."""
    module.SimpleQueue = module._PySimpleQueue


def _join_all_at_exit(scheduler: Scheduler) -> None:
    """Interpreter shutdown joins threads in C, so join them here first.

    Callbacks run in reverse order of registration. This one is registered
    before the program starts and therefore runs after, for example, the
    executor callback that tells idle workers to stop.
    """

    def join_all() -> None:
        for thread in threading.enumerate():
            if not thread.daemon and thread is not threading.main_thread():
                thread.join()

    threading._register_atexit(join_all)  # type: ignore[attr-defined]
