"""One harmless use of each source."""
import os
import random
import threading
import time
import uuid

os.makedirs("misc", exist_ok=True)
for number in range(4):
    open(f"misc/{number}", "w").close()
begin = time.monotonic()  # DECOY: clock
random.random()  # DECOY: rng
request = uuid.uuid4()  # DECOY: entropy
total = sum(len(word) for word in {"aa", "bb", "cc"})  # DECOY: hashseed
count = len(os.listdir("misc"))  # DECOY: dirorder
helper = threading.Thread(target=time.sleep, args=(0.001,))  # DECOY: threads
helper.start()
helper.join()
same = id(request) == id(request)  # DECOY: identity
print(total, count, same)
