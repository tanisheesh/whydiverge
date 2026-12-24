"""Threads, time and set order, plus a decoy draw."""
import random
import threading
import time

unused = random.random()  # DECOY: rng
events = []


def emit(number):
    time.sleep(0.002)
    events.append(number)


group = [threading.Thread(target=emit, args=(n,)) for n in range(8)]  # CAUSE: threads
for thread in group:
    thread.start()
for thread in group:
    thread.join()
print("events", events)  # DIVERGE
print("epoch", time.time_ns() // 100 % 8191)  # CAUSE: clock
print("owner", {"ann", "bob", "cat", "dan"}.pop())  # CAUSE: hashseed
