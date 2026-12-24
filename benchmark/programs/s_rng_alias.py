"""Shuffles through an import alias."""
from random import shuffle as mix

cards = list(range(10))
mix(cards)  # CAUSE: rng
print(cards)
