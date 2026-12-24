"""Creates identifiers and only counts them."""
import os
import uuid

ids = [uuid.uuid4() for _ in range(3)]  # DECOY: entropy
salt = os.urandom(8)  # DECOY: entropy
print(len(ids), len(salt))
