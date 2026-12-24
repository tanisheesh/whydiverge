"""Threaded example for the baseline tools: real threads race on a list."""

import asyncio
import threading
import time


def worker(name: str, log: list[str]) -> None:
    time.sleep(0.001)
    log.append(name)


def race() -> list[str]:
    log: list[str] = []
    threads = [threading.Thread(target=worker, args=(name, log)) for name in "abcdefgh"]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    print("".join(log))
    return log


async def main() -> list[str]:
    """Async wrapper: the simulators only accept a coroutine function."""
    return race()


async def main_socket() -> bytes:
    """Raw socket readiness through the loop, as a select-based system needs."""
    import socket

    left, right = socket.socketpair()
    left.setblocking(False)
    right.setblocking(False)
    loop = asyncio.get_running_loop()
    await loop.sock_sendall(left, b"x")
    return await loop.sock_recv(right, 1)


if __name__ == "__main__":
    race()
