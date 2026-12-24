"""A small program that does not always print the same thing."""

import time

started = time.perf_counter()

orders = {"tea": 3, "coffee": 5, "cocoa": 2, "juice": 4}
urgent = {name for name, count in orders.items() if count > 2}

for name in urgent:
    print("pack", name)

shift = "early" if time.time_ns() // 100 % 2 else "late"
print("shift", shift)

elapsed = time.perf_counter() - started
