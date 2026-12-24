"""Processes files in listing order."""
import os

os.makedirs("segments", exist_ok=True)
for number in range(6):
    open(f"segments/{number}.log", "w").close()
names = os.listdir("segments")  # CAUSE: dirorder
for name in names:
    print("replay", name)
