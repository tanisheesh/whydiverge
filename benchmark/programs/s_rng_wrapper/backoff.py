"""Retry helper."""
import random


def jitter(attempt):
    return round(random.random() * 2**attempt, 6)  # CAUSE: rng
