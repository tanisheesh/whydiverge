"""Three independent causes."""
import random
import time

if time.time_ns() // 100 % 2:  # CAUSE: clock
    print("tick")
if random.random() < 0.5:  # CAUSE: rng
    print("heads")
for color in {"red", "green", "blue"}:  # CAUSE: hashseed
    print(color)
