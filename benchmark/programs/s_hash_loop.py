"""Iterates a set of strings."""
peers = {"alpha", "beta", "gamma", "delta", "epsilon"}
for peer in peers:  # CAUSE: hashseed
    if peer.startswith("a"):
        print("found", peer)
        break
    print("skipped", peer)
