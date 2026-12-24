"""Token from the operating system."""
import os

token = os.urandom(4)  # CAUSE: entropy
if token[0] % 2:
    print("odd", token.hex())
else:
    print("even", token.hex())
