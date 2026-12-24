"""Asyncio workers with random delays, a timestamp and a set."""
import asyncio
import random
import time


async def worker(name, log):
    await asyncio.sleep(random.random() / 200)  # CAUSE: rng
    log.append(name)


async def main():
    log = []
    await asyncio.gather(*(worker(n, log) for n in range(5)))  # DECOY: threads
    print("finished", log)
    print("stamp", time.time_ns() // 100 % 9973)  # CAUSE: clock
    for region in {"eu", "us", "ap"}:  # CAUSE: hashseed
        print(region)


asyncio.run(main())
