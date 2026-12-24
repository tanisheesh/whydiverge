"""Branches on a memory address."""


class Node:
    pass


node = Node()
token = id(node) >> 16  # CAUSE: identity
if token % 3 == 0:
    print("left")
else:
    print("right", token % 3)
