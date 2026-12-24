"""Collects futures as they complete."""
import time
from concurrent.futures import ThreadPoolExecutor, as_completed


def job(number):  # DIVERGE
    time.sleep(0.003)
    return number


done = []
with ThreadPoolExecutor(6) as pool:  # CAUSE: threads
    futures = [pool.submit(job, n) for n in range(6)]
    for future in as_completed(futures):
        done.append(future.result())  # DIVERGE
print("completed", done)  # DIVERGE
