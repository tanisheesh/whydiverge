"""Two kinds of randomness that need different controls."""
import os
import random

nonce = int.from_bytes(os.urandom(2))  # CAUSE: entropy
jitter = random.uniform(0, 1)  # CAUSE: rng
print("nonce", nonce)
print("jitter", round(jitter, 4))
