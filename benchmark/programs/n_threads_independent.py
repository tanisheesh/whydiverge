"""Threads that share nothing and are collected in order."""
import threading

squares = [0] * 6


def square(index):
    squares[index] = index * index


threads = [threading.Thread(target=square, args=(n,)) for n in range(6)]  # DECOY: threads
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
print(squares)
