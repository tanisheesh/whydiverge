"""Threads race, and the result is stamped."""
import threading
import time

results = []


def run(number):
    time.sleep(0.002)
    results.append(number)


pool = [threading.Thread(target=run, args=(n,)) for n in range(8)]  # CAUSE: threads
for thread in pool:
    thread.start()
for thread in pool:
    thread.join()
print(results, time.time())  # CAUSE: clock
