"""Threads append to a shared list."""
import threading
import time

log = []


def worker(number):
    time.sleep(0.002)
    log.append(number)


threads = [threading.Thread(target=worker, args=(n,)) for n in range(8)]  # CAUSE: threads
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
print("order", log)  # DIVERGE
