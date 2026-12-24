"""Workload: three PySyncObj nodes in one process, connected over loopback.

Each node increments a replicated counter and writes to a replicated
dictionary. The program prints who was elected and the replicated state.

With ``--python-clock``, PySyncObj uses ``time.monotonic``. On Windows it
otherwise reads the clock through ctypes, where no Python-level patch helps.
"""

import sys
import time
import types

if "--python-clock" in sys.argv:
    clock = types.ModuleType("pysyncobj.monotonic")
    clock.monotonic = lambda: time.monotonic()  # noqa: PLW0108 - looks the function up each time
    sys.modules["pysyncobj.monotonic"] = clock

from pysyncobj import SyncObj, SyncObjConf, replicated

ADDRESSES = [f"127.0.0.1:{port}" for port in (42171, 42172, 42173)]
LIMIT = 20.0


class Store(SyncObj):
    """A counter and an ordered list of the operations that were applied."""

    def __init__(self, own: str) -> None:
        others = [address for address in ADDRESSES if address != own]
        super().__init__(own, others, SyncObjConf(autoTick=True, dynamicMembershipChange=False))
        self.total = 0
        self.applied: list[str] = []

    @replicated
    def add(self, name: str, amount: int) -> int:
        self.total += amount
        self.applied.append(name)
        return self.total


def wait_for(condition: object, what: str) -> None:
    """Poll like a client would."""
    end = time.monotonic() + LIMIT
    while not condition():
        if time.monotonic() > end:
            raise SystemExit(f"gave up waiting for {what}")
        time.sleep(0.02)


def main() -> None:
    nodes = [Store(address) for address in ADDRESSES]
    wait_for(lambda: all(node.isReady() for node in nodes), "the cluster")
    leader = nodes[0]._getLeader()
    print("leader", leader)
    print("term", nodes[0].getStatus()["raft_term"])
    for turn in range(2):
        for index, node in enumerate(nodes):
            node.add(f"n{index}t{turn}", index + 1)
    wait_for(lambda: all(len(node.applied) == 6 for node in nodes), "replication")
    for index, node in enumerate(nodes):
        print("node", index, node.total, node.applied)
    for node in nodes:
        node.destroy()


if __name__ == "__main__":
    main()
