"""Uses the shared generator without a seed."""
import random

total = 0
for turn in range(4):
    roll = random.randint(1, 6)  # CAUSE: rng
    if roll > 3:
        total += roll
print("total", total)
