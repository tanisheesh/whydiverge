"""An address and a time, plus a seeded generator."""
import random
import time

random.seed(7)
noise = [random.random() for _ in range(3)]  # DECOY: rng
handle = object()
print("handle", id(handle) >> 16 & 255)  # CAUSE: identity
print("minute part", time.perf_counter_ns() // 100 % 1000)  # CAUSE: clock
