"""Runs one thread at a time and switches only at blocking calls.

The running thread holds a baton. It hands the baton over when it waits for a
lock, sleeps, joins, polls a socket or ends. The next thread is chosen in
creation order, so the schedule is a function of the program and not of the
operating system.
"""

from __future__ import annotations

import _thread
import sys

from whydiverge_rt import originals
from whydiverge_rt.vclock import VirtualClock

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

DEADLOCK_EXIT = 97
_POLL_SECONDS = 0.0005


def _closed_gate() -> Any:
    gate = originals.allocate_lock()
    gate.acquire()
    return gate


class Worker:
    """A thread known to the scheduler."""

    def __init__(self, index: int) -> None:
        self.index = index
        self.gate = _closed_gate()
        self.ready: Callable[[], bool] | None = None
        self.deadline: float | None = None
        self.real_deadline = 0.0
        self.polls_io = False
        self.woken = True
        self.done = False


class Scheduler:
    """All state is touched only by the thread that holds the baton."""

    def __init__(self, clock: VirtualClock, on_deadlock: Callable[[], None]) -> None:
        self._clock = clock
        self._on_deadlock = on_deadlock
        self._time = 0.0
        self._local: Any = _thread._local()
        self._foreign_seen = False
        self.workers: list[Worker] = []
        self._local.worker = self.new_worker()

    def new_worker(self) -> Worker:
        """Register a thread that is about to start."""
        worker = Worker(len(self.workers))
        self.workers.append(worker)
        return worker

    def current(self) -> Worker | None:
        """The calling thread's worker, or None for threads started outside Python."""
        worker: Worker | None = getattr(self._local, "worker", None)
        return worker

    def enter(self, worker: Worker) -> None:
        """First call of a new thread: wait for the baton."""
        self._local.worker = worker
        worker.gate.acquire()

    def leave(self, worker: Worker) -> None:
        """Last call of a thread: pass the baton on."""
        worker.done = True
        if any(not other.done for other in self.workers):
            self._next(worker).gate.release()

    def block(
        self, ready: Callable[[], bool] | None, timeout: float | None, *, polls_io: bool = False
    ) -> bool:
        """Let others run until ``ready()`` or the timeout. Returns False on timeout.

        ``ready=None`` means the caller can continue at once (a plain yield),
        unless there is a timeout, in which case it is a sleep.
        """
        me = self.current()
        if me is None:
            return self._foreign_block(ready, timeout)
        me.ready, me.polls_io = ready, polls_io
        me.deadline = None if timeout is None else self._time + max(timeout, 0.0)
        me.real_deadline = originals.monotonic() + max(timeout or 0.0, 0.0)
        chosen = self._next(me)
        if chosen is not me:
            chosen.gate.release()
            me.gate.acquire()
        me.ready, me.deadline, me.polls_io = None, None, False
        return me.woken

    def _foreign_block(self, ready: Callable[[], bool] | None, timeout: float | None) -> bool:
        self._foreign_seen = True
        limit = None if timeout is None else originals.monotonic() + timeout
        while ready is None or not ready():
            if limit is not None and originals.monotonic() >= limit:
                return False
            if ready is None and limit is None:
                return True
            originals.sleep(_POLL_SECONDS)
        return True

    def _next(self, me: Worker) -> Worker:
        """Choose who runs next. May wait in real time when everyone is asleep."""
        order = self.workers[me.index + 1 :] + self.workers[: me.index + 1]
        while True:
            alive = [worker for worker in order if not worker.done]
            for worker in alive:
                runnable = worker.deadline is None if worker.ready is None else worker.ready()
                if runnable:
                    worker.woken = True
                    return worker
            sleepers = [worker for worker in alive if worker.deadline is not None]
            first = min(sleepers, key=lambda w: (w.deadline, w.index), default=None)
            outside_help = self._foreign_seen or any(worker.polls_io for worker in alive)
            if outside_help and (first is None or originals.monotonic() < first.real_deadline):
                originals.sleep(_POLL_SECONDS)
                continue
            if first is None:
                self._deadlock()
                continue
            originals.sleep(max(0.0, first.real_deadline - originals.monotonic()))
            self._advance(first.deadline or 0.0)
            first.woken = False
            return first

    def _advance(self, moment: float) -> None:
        self._clock.advance(moment - self._time)
        self._time = max(self._time, moment)

    def _deadlock(self) -> None:
        sys.stderr.write("whydiverge: deadlock while threads are serialised\n")
        sys.stderr.flush()
        self._on_deadlock()
        originals.os_exit(DEADLOCK_EXIT)

    def after_fork(self) -> None:
        """Only the forking thread exists in the child."""
        me = self.current()
        for worker in self.workers:
            worker.done = worker is not me
