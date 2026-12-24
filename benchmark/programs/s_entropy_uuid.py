"""Random identifier through an alias."""
from uuid import uuid4 as new_id

node = str(new_id())  # CAUSE: entropy
print("node", node)
