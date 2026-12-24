"""A clock branch and a random branch."""
import random
import time

if time.time_ns() // 100 % 2:  # CAUSE: clock
    print("odd tick")
if random.random() < 0.5:  # CAUSE: rng
    print("heads")
