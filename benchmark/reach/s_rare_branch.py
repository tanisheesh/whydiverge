"""Takes another branch in about one run of 25."""

import random

if random.random() < 0.04:  # CAUSE: rng
    print("slow path")
else:
    print("fast path")
