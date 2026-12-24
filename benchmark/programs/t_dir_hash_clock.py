"""Listing order, set order and a timestamp, plus a decoy thread."""
import os
import threading
import time

os.makedirs("store", exist_ok=True)
for number in range(5):
    open(f"store/{number}", "w").close()
warm = threading.Thread(target=lambda: None)  # DECOY: threads
warm.start()
warm.join()
print("files", os.listdir("store"))  # CAUSE: dirorder
print("tags", list({"x1", "x2", "x3", "x4"}))  # CAUSE: hashseed
print("at", time.time_ns())  # CAUSE: clock
