"""Works until a deadline, so the number of steps depends on speed."""
import time

end = time.perf_counter() + 0.002  # CAUSE: clock
count = 0
while time.perf_counter() < end:  # CAUSE: clock
    count += 1
print("iterations", count)
