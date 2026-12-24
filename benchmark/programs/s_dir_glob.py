"""Finds files with glob, through an alias."""
import os
from glob import glob as find

os.makedirs("shards", exist_ok=True)
for number in range(7):
    open(f"shards/{number}.bin", "w").close()
paths = [os.path.basename(path) for path in find("shards/*.bin")]  # CAUSE: dirorder
print(paths)
