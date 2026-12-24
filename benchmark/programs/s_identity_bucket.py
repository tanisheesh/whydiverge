"""Uses an address as a shard key."""
sessions = [object() for _ in range(3)]
shards = []
for session in sessions:
    shards.append(id(session) // 65536 % 13)  # CAUSE: identity
print("shards", shards)
