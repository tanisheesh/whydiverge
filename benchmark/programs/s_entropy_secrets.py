"""Picks a leader with the secrets module."""
import secrets

nodes = ["a", "b", "c", "d", "e", "f", "g"]
leader = secrets.choice(nodes)  # CAUSE: entropy
print("leader", leader, secrets.randbelow(1000))  # CAUSE: entropy
