"""Draws until it is lucky."""

import random

tries = 1
while random.random() < 0.8:  # CAUSE: rng
    tries += 1
