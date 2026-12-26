"""Signs in."""

import sys

with open("arrivals.txt", "a") as book:
    book.write(sys.argv[1] + " ")
