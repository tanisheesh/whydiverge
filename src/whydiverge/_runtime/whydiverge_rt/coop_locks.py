"""Lock types that hand the baton over instead of blocking the whole process."""

from __future__ import annotations

from whydiverge_rt import originals
from whydiverge_rt.scheduler import Scheduler

TYPE_CHECKING = False
if TYPE_CHECKING:
    from types import TracebackType
    from typing import Any


def make_lock_types(scheduler: Scheduler) -> tuple[type, type]:
    """Return replacements for ``threading.Lock`` and ``threading.RLock``."""

    class Lock:
        """Same interface as ``_thread.lock``."""

        def __init__(self) -> None:
            self._held = False

        def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
            if not blocking and timeout != -1:
                raise ValueError("can't specify a timeout for a non-blocking call")
            if timeout < 0 and timeout != -1:
                raise ValueError("timeout value must be a non-negative number")
            if self._held:
                if not blocking:
                    return False
                limit = None if timeout == -1 else timeout
                if not scheduler.block(lambda: not self._held, limit):
                    return False
            self._held = True
            return True

        def release(self) -> None:
            if not self._held:
                raise RuntimeError("release unlocked lock")
            self._held = False

        def locked(self) -> bool:
            return self._held

        def _at_fork_reinit(self) -> None:
            self._held = False

        def __enter__(self) -> bool:
            return self.acquire()

        def __exit__(
            self,
            kind: type[BaseException] | None,
            error: BaseException | None,
            trace: TracebackType | None,
        ) -> None:
            self.release()

    class RLock:
        """Same interface as ``_thread.RLock``, including the ``Condition`` hooks."""

        def __init__(self) -> None:
            self._block = Lock()
            self._owner: int | None = None
            self._count = 0

        def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
            me = originals.get_ident()
            if self._owner == me:
                self._count += 1
                return True
            if not self._block.acquire(blocking, timeout):
                return False
            self._owner, self._count = me, 1
            return True

        def release(self) -> None:
            if self._owner != originals.get_ident():
                raise RuntimeError("cannot release un-acquired lock")
            self._count -= 1
            if self._count == 0:
                self._owner = None
                self._block.release()

        def locked(self) -> bool:
            return self._block.locked()

        def _is_owned(self) -> bool:
            return self._owner == originals.get_ident()

        def _recursion_count(self) -> int:
            return self._count if self._is_owned() else 0

        def _release_save(self) -> tuple[int, int | None]:
            state = (self._count, self._owner)
            self._count, self._owner = 0, None
            self._block.release()
            return state

        def _acquire_restore(self, state: tuple[int, int | None]) -> None:
            self._block.acquire()
            self._count, self._owner = state

        def _at_fork_reinit(self) -> None:
            self._block._at_fork_reinit()
            self._owner, self._count = None, 0

        def __enter__(self) -> bool:
            return self.acquire()

        def __exit__(
            self,
            kind: type[BaseException] | None,
            error: BaseException | None,
            trace: TracebackType | None,
        ) -> None:
            self.release()

    exported: Any = (Lock, RLock)
    return exported  # type: ignore[no-any-return]
