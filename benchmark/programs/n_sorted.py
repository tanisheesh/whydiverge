"""Sorts everything that has no order."""
import os

os.makedirs("things", exist_ok=True)
for number in range(5):
    open(f"things/{number}", "w").close()
print(sorted(os.listdir("things")))  # DECOY: dirorder
print(sorted({"b", "a", "c"}))  # DECOY: hashseed
