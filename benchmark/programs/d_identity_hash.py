"""An address and a set of strings, plus an unused id."""
import uuid

trace_id = uuid.uuid4()  # DECOY: entropy
routes = {"/a", "/b", "/c", "/d", "/e"}
print("routes", *routes)  # CAUSE: hashseed
marker = object()
print("page", id(marker) >> 16 & 1023)  # CAUSE: identity
