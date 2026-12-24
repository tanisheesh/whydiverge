"""A timestamp and a set, plus an unused timer."""
import time
from time import monotonic as timer

started = timer()  # DECOY: clock
tags = {"red", "green", "blue", "cyan"}
print("first tag", next(iter(tags)))  # CAUSE: hashseed
print("batch", time.time_ns() // 100 % 97)  # CAUSE: clock
elapsed = timer() - started  # DECOY: clock
