"""Joins a set that is stored on an object."""


class Cluster:
    def __init__(self):
        self.members = set()

    def add(self, name):
        self.members.add(name)

    def describe(self):
        return ",".join(self.members)  # CAUSE: hashseed


cluster = Cluster()
for name in ["n1", "n2", "n3", "n4", "n5", "n6"]:
    cluster.add(name)
print(cluster.describe())
