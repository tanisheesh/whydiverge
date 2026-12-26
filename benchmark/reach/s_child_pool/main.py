"""Workers of a process pool create the identifiers."""

import multiprocessing
import uuid


def label(number):
    return f"{number}-{uuid.uuid4()}"  # CAUSE: entropy


if __name__ == "__main__":
    with multiprocessing.get_context("spawn").Pool(1) as pool:
        print(pool.map(label, range(3)))
