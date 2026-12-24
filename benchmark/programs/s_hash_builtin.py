"""Places a key with the built-in hash."""
key = "user:1234"
slot = hash(key) % 16  # CAUSE: hashseed
print("slot", slot)
