"""Waits that happen inside C: ``select``, ``poll``, IOCP, sockets, conditions.

With the clock control, a wait that timed out moves the controlled clock by
its timeout. With the threads control, a wait lets other threads run.
"""

from __future__ import annotations

import threading

from whydiverge_rt import TYPE_CHECKING
from whydiverge_rt.imports import BuiltinLike, PostImport
from whydiverge_rt.scheduler import Scheduler
from whydiverge_rt.vclock import VirtualClock

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

_INFINITE = 0xFFFFFFFF
_READS = ("recv", "recv_into", "recvfrom", "recvfrom_into", "accept")


class Waiter:
    """Turns "call with a timeout" into a cooperative and clock-aware wait."""

    def __init__(self, clock: VirtualClock, scheduler: Scheduler | None) -> None:
        self._clock = clock
        self._scheduler = scheduler

    def wait(self, poll: Callable[[float | None], Any], timeout: float | None) -> Any:
        """``poll(t)`` waits up to ``t`` seconds and returns something falsy on timeout."""
        if self._scheduler is None:
            result = poll(timeout)
            if not result and timeout:
                self._clock.advance(timeout)
            return result
        found: list[Any] = [poll(0.0)]
        if found[0]:
            return found[0]
        if timeout is not None and timeout <= 0:
            self._scheduler.block(None, None)
            return poll(0.0)

        def ready() -> bool:
            found[0] = poll(0.0)
            return bool(found[0])

        self._scheduler.block(ready, timeout, polls_io=True)
        return found[0] or poll(0.0)


def _patch_select(module: Any, waiter: Waiter) -> None:
    real_select = module.select

    def select(rlist: Any, wlist: Any, xlist: Any, timeout: float | None = None) -> Any:
        rlist, wlist, xlist = list(rlist), list(wlist), list(xlist)

        def poll(limit: float | None) -> Any:
            found = real_select(rlist, wlist, xlist, limit)
            return found if any(found) else None

        return waiter.wait(poll, timeout) or ([], [], [])

    module.select = BuiltinLike("select", select)
    if hasattr(module, "poll"):
        real_poll = module.poll
        module.poll = BuiltinLike("poll", lambda: _Poller(real_poll(), waiter, 1000.0))
    if hasattr(module, "epoll"):
        module.epoll = _epoll_type(module.epoll, waiter)


class _Poller:
    """Wraps ``select.poll`` objects, whose timeout is in milliseconds."""

    def __init__(self, real: Any, waiter: Waiter, scale: float) -> None:
        self._real = real
        self._waiter = waiter
        self._scale = scale

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)

    def poll(self, timeout: float | None = None, *extra: Any) -> Any:
        endless = timeout is None or timeout < 0

        def attempt(limit: float | None) -> Any:
            return self._real.poll(-1 if limit is None else limit * self._scale, *extra)

        return self._waiter.wait(attempt, None if endless else (timeout or 0.0) / self._scale)


def _epoll_type(real_epoll: Any, waiter: Waiter) -> Any:
    class epoll(_Poller):  # noqa: N801 - replaces a stdlib name
        """Wraps ``select.epoll``, whose timeout is in seconds."""

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(real_epoll(*args, **kwargs), waiter, 1.0)

        def __enter__(self) -> epoll:
            return self

        def __exit__(self, *_: object) -> None:
            self._real.close()

    return epoll


def _patch_overlapped(module: Any, waiter: Waiter) -> None:
    real = module.GetQueuedCompletionStatus

    def get_status(port: int, milliseconds: int) -> Any:
        def poll(limit: float | None) -> Any:
            return real(port, _INFINITE if limit is None else round(limit * 1000))

        endless = milliseconds == _INFINITE
        return waiter.wait(poll, None if endless else milliseconds / 1000)

    module.GetQueuedCompletionStatus = get_status


def _patch_socket(module: Any, scheduler: Scheduler) -> None:
    import select as select_module  # noqa: PLC0415 - may itself be patched, import late

    def install(name: str) -> None:
        real = getattr(module.socket, name)

        def read(self: Any, *args: Any, **kwargs: Any) -> Any:
            limit = self.gettimeout()
            if limit != 0:
                readable, _, _ = select_module.select([self], [], [], limit)
                if not readable:
                    raise TimeoutError("timed out")
            return real(self, *args, **kwargs)

        setattr(module.socket, name, read)

    for name in _READS:
        install(name)


def _patch_condition(clock: VirtualClock) -> None:
    """``Event``, ``Semaphore``, ``Queue`` and ``Barrier`` all wait through this."""
    cls: Any = threading.Condition
    real_wait = cls.wait

    def wait(self: Any, timeout: float | None = None) -> bool:
        signalled = bool(real_wait(self, timeout))
        if not signalled and timeout:
            clock.advance(timeout)
        return signalled

    cls.wait = wait


def install(clock: VirtualClock, scheduler: Scheduler | None, hooks: PostImport) -> None:
    """Patch every blocking call this module knows."""
    waiter = Waiter(clock, scheduler)
    if scheduler is None:
        _patch_condition(clock)
    else:
        active = scheduler
        hooks.when_imported("socket", lambda module: _patch_socket(module, active))
    hooks.when_imported("select", lambda module: _patch_select(module, waiter))
    hooks.when_imported("_overlapped", lambda module: _patch_overlapped(module, waiter))
