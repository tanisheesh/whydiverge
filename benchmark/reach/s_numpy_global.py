"""Uses NumPy's shared generator, which C code seeds."""

import numpy as np

noise = np.random.rand(3)  # CAUSE: rng
print("above" if noise[0] > 0.5 else "below", noise.round(3))
