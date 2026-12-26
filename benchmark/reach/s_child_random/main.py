"""The difference is in the control flow of a child process and is never printed."""

import subprocess
import sys

subprocess.run([sys.executable, "worker.py"], check=True)
print("done")
