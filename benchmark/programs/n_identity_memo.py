"""Uses addresses only as dictionary keys."""
items = [[1], [2], [3]]
memo = {}
for item in items:
    memo[id(item)] = sum(item)  # DECOY: identity
print(sum(memo.values()), len(memo))
