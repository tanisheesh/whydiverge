"""Listing order and hash placement."""
import os

os.makedirs("parts", exist_ok=True)
for number in range(6):
    open(f"parts/p{number}", "w").close()
layout = []
for name in os.listdir("parts"):  # CAUSE: dirorder
    layout.append(name)
print("layout", layout)
print("home", hash("p0") % 1009)  # CAUSE: hashseed
