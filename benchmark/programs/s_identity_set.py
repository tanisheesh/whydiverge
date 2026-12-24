"""Iterates a large set of plain objects, which hash by address."""
# UNCONTROLLED: win32


class Item:
    def __init__(self, number):
        self.number = number


items = [Item(number) for number in range(6000)]
unique = set(items)
picked = [item.number for item in list(unique)[:5]]  # CAUSE: identity
print("picked", picked)
