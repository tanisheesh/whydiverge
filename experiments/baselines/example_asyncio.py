"""Asyncio example for the baseline tools: a jittered sleep decides who wins."""

import asyncio
import random
import time


async def worker(name: str, log: list[str]) -> None:
    await asyncio.sleep(random.random() / 100)
    log.append(name)


async def main() -> list[str]:
    log: list[str] = []
    await asyncio.gather(*(worker(name, log) for name in "abcd"))
    log.append(f"parity={int(time.time() * 1000) % 2}")
    print(" ".join(log))
    return log


if __name__ == "__main__":
    asyncio.run(main())
