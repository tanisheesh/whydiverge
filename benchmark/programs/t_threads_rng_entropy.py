"""Racing threads, a random delay and a random id."""
import random
import threading
import time
import uuid

finished = []


def task(number):
    time.sleep(0.002)
    finished.append(number)


threads = [threading.Thread(target=task, args=(n,)) for n in range(8)]  # CAUSE: threads
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
print("finished", finished)  # DIVERGE
print("delay", random.randint(0, 9999))  # CAUSE: rng
print("run id", uuid.uuid4())  # CAUSE: entropy
