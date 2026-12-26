"""One cause shows up in every run, the other in about one run of 25."""

import random
import uuid

print("request", uuid.uuid4())  # CAUSE: entropy
if random.random() < 0.04:  # CAUSE: rng
    print("retried")
