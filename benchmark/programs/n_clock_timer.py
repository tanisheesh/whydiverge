"""Measures itself but never uses the result."""
import time

start = time.perf_counter()  # DECOY: clock
values = [number * number for number in range(100)]
duration = time.perf_counter() - start  # DECOY: clock
print(sum(values))
