"""Same, through an import alias."""
from time import monotonic as tick

phase = int(tick() * 1_000) % 5  # CAUSE: clock
for step in range(phase):
    print("step", step)
print("done")
