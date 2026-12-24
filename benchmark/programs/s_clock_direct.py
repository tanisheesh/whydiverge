"""Branches on the wall clock."""
import time

bucket = time.time_ns() // 100 % 7  # CAUSE: clock
if bucket < 3:
    print("early", bucket)
else:
    print("late", bucket)
