"""A NumPy generator without a seed, next to a timestamp. The other generator is seeded."""

import time

import numpy as np

fixed = np.random.default_rng(7)  # DECOY: rng
free = np.random.default_rng()  # CAUSE: rng
print("weights", fixed.normal(size=2).round(3), free.permutation(8))
print("saved at", time.time_ns())  # CAUSE: clock
