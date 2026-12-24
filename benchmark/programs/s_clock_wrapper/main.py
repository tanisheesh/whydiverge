"""Reads the clock through a project module that re-exports it."""
from clockutil import now

value = int(now() * 1_000_000) % 9  # CAUSE: clock
print("slot", value)
