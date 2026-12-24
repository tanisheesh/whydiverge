"""Two consumers share a queue."""
import queue
import threading
import time

tasks = queue.Queue()
handled = []


def consume(name):
    while True:
        item = tasks.get()  # DIVERGE
        if item is None:  # DIVERGE
            return
        handled.append((name, item))
        time.sleep(0.001)


workers = [threading.Thread(target=consume, args=(n,)) for n in "xy"]  # CAUSE: threads
for worker in workers:
    worker.start()
for number in range(10):
    tasks.put(number)
for _ in workers:
    tasks.put(None)
for worker in workers:
    worker.join()
print(handled)  # DIVERGE
