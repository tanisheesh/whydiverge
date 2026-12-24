"""Leaks an address into a label."""


def label(item):
    return f"item-{id(item):x}"  # CAUSE: identity


print(label([1, 2, 3]))
