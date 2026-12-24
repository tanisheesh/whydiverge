"""Address, entropy and listing order, plus a decoy timer."""
import os
import secrets
import time

begun = time.perf_counter()  # DECOY: clock
os.makedirs("blobs", exist_ok=True)
for number in range(5):
    open(f"blobs/{number}", "w").close()
print("order", os.listdir("blobs"))  # CAUSE: dirorder
print("key", secrets.token_hex(3))  # CAUSE: entropy
holder = object()
print("arena", id(holder) >> 16 & 4095)  # CAUSE: identity
spent = time.perf_counter() - begun  # DECOY: clock
