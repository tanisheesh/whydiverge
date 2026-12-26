"""Two processes race. No control reaches this, so the right answer is a residual."""

import subprocess
import sys
from pathlib import Path

# UNCONTROLLED: win32
# UNCONTROLLED: linux
people = [
    subprocess.Popen([sys.executable, "arrive.py", name])  # CAUSE: threads
    for name in ("ada", "bob", "eve")
]
for person in people:
    person.wait()
book = Path("arrivals.txt")
print(book.read_text())
book.unlink()
