"""Takes the first directory entry."""
from os import makedirs, scandir

makedirs("spool", exist_ok=True)
for number in range(6):
    open(f"spool/{number}.job", "w").close()
with scandir("spool") as entries:  # CAUSE: dirorder
    first = next(entries).name  # DIVERGE
print("first job", first)
