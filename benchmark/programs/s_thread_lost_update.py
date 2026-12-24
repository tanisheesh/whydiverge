"""Unprotected read-modify-write, with a pause that lets others in."""
import threading
import time

balance = 0


def deposit():
    global balance
    for _ in range(5):
        seen = balance  # DIVERGE
        time.sleep(0.0005)
        balance = seen + 1  # DIVERGE


threads = [threading.Thread(target=deposit) for _ in range(6)]  # CAUSE: threads
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
print("balance", balance)  # DIVERGE
