"""Lists the difference of two sets."""
wanted = {"read", "write", "admin", "audit", "delete"}
granted = {"read"}
missing = list(wanted - granted)  # CAUSE: hashseed
print("first missing", missing[0], len(missing))
