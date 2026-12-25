"""Check two results on real systems without whydiverge.

    python experiments/systems/plain_checks.py [--results FOLDER]

Counts how many different results plain runs give. Writes
``results/systems/<platform>/checks/plain.json``. Needs ``run.py --fetch``.
"""

import argparse
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

from run import HERE, RESULTS, TARGETS, interpreter

RUNS = 58
SEEDED = (
    "import networkx as nx; "
    "print(sorted(nx.maximal_independent_set(nx.les_miserables_graph(), seed=1)))"
)
CHECKS = {
    "huey, order of finished tasks": ("huey", [str(HERE / "huey_consumer.py")], {}),
    "networkx, seed=1": ("networkx", ["-c", SEEDED], {}),
    "networkx, seed=1, PYTHONHASHSEED=0": ("networkx", ["-c", SEEDED], {"PYTHONHASHSEED": "0"}),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args()
    results = {}
    for name, (target, arguments, extra) in CHECKS.items():
        folder = TARGETS / target
        environment = {**os.environ, "PYTHONPATH": str(folder), **extra}
        command = [str(interpreter()), *arguments]
        seen: Counter[str] = Counter()
        for _ in range(RUNS):
            done = subprocess.run(
                command, cwd=folder, env=environment, capture_output=True, text=True, check=True
            )
            seen[done.stdout.splitlines()[0]] += 1
        results[name] = {"runs": RUNS, "different": len(seen), "most_common": max(seen.values())}
        print(name, results[name])
    path = args.results / "checks" / "plain.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
