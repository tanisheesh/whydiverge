"""The controlled clock.

It moves by a fixed tick on every read, by the full duration on every sleep,
and by the full timeout on every wait that timed out. Each thread has its own
offset, inherited at creation and merged at join, so that the values do not
depend on how threads interleave. When threads are serialised there is one
shared offset, because the order of reads is then fixed.
"""

from whydiverge_rt.streams import ThreadState

TICK = 1e-5
WALL_EPOCH = 1_750_000_000.0
MONOTONIC_EPOCH = 1_000.0


class VirtualClock:
    """Offset in seconds since the start of the run."""

    def __init__(self, local: ThreadState, *, shared: bool) -> None:
        self._local = local
        self._shared = shared
        self._offset = 0.0

    def now(self) -> float:
        """Current offset, without moving the clock."""
        return self._offset if self._shared else self._local.offset

    def advance(self, seconds: float) -> None:
        """Move the clock forward."""
        if seconds <= 0:
            return
        if self._shared:
            self._offset += seconds
        else:
            self._local.offset += seconds

    def read(self) -> float:
        """Move by one tick and return the offset."""
        self.advance(TICK)
        return self.now()

    def inherit(self, offset: float) -> None:
        """Start a new thread at its creator's time."""
        self._local.offset = offset

    def merge(self, offset: float) -> None:
        """After a join, time is at least the joined thread's time."""
        if not self._shared:
            self._local.offset = max(self._local.offset, offset)
