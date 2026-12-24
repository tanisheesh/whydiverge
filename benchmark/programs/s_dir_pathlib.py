"""Loads plugins with pathlib."""
from pathlib import Path

folder = Path("plugins")
folder.mkdir(exist_ok=True)
for name in ["auth", "cache", "log", "trace", "zip"]:
    (folder / f"{name}.txt").touch()
loaded = []
for item in folder.iterdir():  # CAUSE: dirorder
    loaded.append(item.stem)
print("loaded", loaded)
