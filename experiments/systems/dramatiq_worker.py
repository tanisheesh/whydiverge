"""Workload: a Dramatiq worker with four threads and the in-memory broker.

Eight jobs are sent. Three of them fail once and are retried by Dramatiq after
its usual random delay. The program prints the order in which jobs finished.
"""

import time

import dramatiq
from dramatiq.brokers.stub import StubBroker

JOBS = 8
FLAKY = {1, 4, 6}
LIMIT = 20_000

broker = StubBroker()
dramatiq.set_broker(broker)
attempts: dict[int, int] = {}
finished: list[int] = []


@dramatiq.actor(max_retries=3, min_backoff=20, max_backoff=100)
def fetch(job: int) -> None:
    attempts[job] = attempts.get(job, 0) + 1
    time.sleep(0.005)
    if job in FLAKY and attempts[job] == 1:
        raise ConnectionError(f"job {job} lost its connection")
    finished.append(job)


def main() -> None:
    worker = dramatiq.Worker(broker, worker_threads=4, worker_timeout=100)
    worker.start()
    for job in range(JOBS):
        fetch.send(job)
    broker.join(fetch.queue_name, timeout=LIMIT)
    worker.stop()
    print("finished", finished)
    print("attempts", sorted(attempts.items()))


if __name__ == "__main__":
    main()
