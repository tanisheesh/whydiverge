"""Random sampling of a set, and a sorted listing that cannot matter."""
import os
import random

os.makedirs("inputs", exist_ok=True)
for number in range(4):
    open(f"inputs/{number}.txt", "w").close()
files = sorted(os.listdir("inputs"))  # DECOY: dirorder
words = {"kiwi", "plum", "pear", "lime", "fig"}
for word in words:  # CAUSE: hashseed
    print(word)
print(files[random.randrange(4)], random.randrange(10**6))  # CAUSE: rng
