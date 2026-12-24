"""Creates its own generator without a seed."""
from random import Random

generator = Random()  # CAUSE: rng
pick = generator.choice(["red", "green", "blue", "black"])  # DIVERGE
print(pick, generator.randrange(1000))
