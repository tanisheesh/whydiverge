"""Every generator has a fixed seed."""
import random

random.seed(1234)
print([random.randint(0, 9) for _ in range(5)])  # DECOY: rng
local = random.Random(99)
print(local.random())
