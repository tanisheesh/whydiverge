"""Workload: a Huey consumer with three worker threads and in-memory storage.

Nine tasks are queued. Two of them fail once and are retried by Huey. The
program prints the order in which tasks finished.
"""

import time

from huey import MemoryHuey

TASKS = 9
FLAKY = {2, 5}
LIMIT = 20.0

queue = MemoryHuey("shop")
attempts: dict[int, int] = {}
finished: list[int] = []


@queue.task(retries=1)
def pack(order: int) -> int:
    attempts[order] = attempts.get(order, 0) + 1
    time.sleep(0.005)
    if order in FLAKY and attempts[order] == 1:
        raise ConnectionError(f"order {order} lost its connection")
    finished.append(order)
    return order


def main() -> None:
    for order in range(TASKS):
        pack(order)
    consumer = queue.create_consumer(workers=3, periodic=False)
    consumer.start()
    end = time.monotonic() + LIMIT
    while len(finished) < TASKS:
        if time.monotonic() > end:
            raise SystemExit("gave up waiting for the tasks")
        time.sleep(0.02)
    consumer.stop(graceful=True)
    print("finished", finished)
    print("attempts", sorted(attempts.items()))


if __name__ == "__main__":
    main()
