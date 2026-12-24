"""Threads race, and the main thread draws a number."""
import random
import threading
import time

arrivals = []


def arrive(number):
    time.sleep(0.002)
    arrivals.append(number)


people = [threading.Thread(target=arrive, args=(n,)) for n in range(8)]  # CAUSE: threads
for person in people:
    person.start()
for person in people:
    person.join()
print("arrivals", arrivals)  # DIVERGE
print("winner", random.choice(range(1000)))  # CAUSE: rng
