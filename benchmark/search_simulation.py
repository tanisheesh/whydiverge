"""How often does the search name the right causes, if one of them is rare?

    python -m benchmark.search_simulation

Real programs are too slow to repeat a search a thousand times. Here a run is a
draw of random numbers: two causes show in most runs, a third one rarely. The
search itself is the real one. Its answers are compared with the three causes.
"""

import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

from benchmark.summary import share, table_lines
from benchmark.workspace import ROOT
from whydiverge import __version__, controls
from whydiverge.attribution import Settings
from whydiverge.lab import DIVERGE, MATCH, Lab, Setup, Verdict
from whydiverge.search import Search

RESULTS = ROOT / "results" / "simulation" / "search.json"
FREQUENT = {"clock": 0.9, "hashseed": 0.8}
RARE = "threads"
RATES = (0.5, 0.1, 0.05, 0.03, 0.02, 0.01, 0.005)
SEARCHES = 1000


@dataclass
class SimulatedLab:
    """Answers like :class:`Lab`. ``causes`` maps each cause to how often it shows."""

    causes: dict[str, float]
    random: random.Random
    runs: int = 0
    observed_sites: dict[str, set[str]] = field(default_factory=dict)

    def judge(
        self,
        setup: Setup,
        pairs: int,
        *,
        tolerated: frozenset[str] = frozenset(),
        exit_codes: frozenset[int | None] | None = None,
        full: bool = False,
    ) -> Verdict:
        """Compare ``2 * pairs`` simulated runs with the first one."""
        del exit_codes  # simulated programs never fail
        verdict = Verdict(MATCH, 1, 0, 0, 0.0)
        while verdict.runs < 2 * pairs and (full or verdict.outcome == MATCH):
            verdict.runs += 1
            verdict.compared += 1
            free = {name: rate for name, rate in self.causes.items() if name not in setup.controls}
            shown = [name for name, rate in free.items() if self.random.random() < rate]
            if shown:
                verdict.diverged += 1
                verdict.signatures = sorted({*verdict.signatures, shown[0]})
                if shown[0] not in tolerated:
                    verdict.outcome = DIVERGE
        self.runs += verdict.runs
        return verdict


def search_once(causes: dict[str, float], seed: str) -> tuple[str, int]:
    """One search. Returns how good the answer is, and the number of runs."""
    lab = SimulatedLab(causes, random.Random(seed))
    search = Search(cast("Lab", lab), Settings(), frozenset(), lambda _: None)
    found = search.minimise(controls.NAMES)
    if found is None:
        return "no answer", lab.runs
    named = set(found.controls)
    if named - set(causes):
        return "wrong cause", lab.runs
    if named == set(causes):
        return "exact", lab.runs
    return ("incomplete, says so" if search.tolerated else "incomplete"), lab.runs


def simulate(rate: float, searches: int = SEARCHES) -> dict[str, Any]:
    """Many searches with a rare cause that shows with probability ``rate``."""
    causes = {**FREQUENT, RARE: rate}
    answers = [search_once(causes, f"{rate}/{number}") for number in range(searches)]
    counts: dict[str, int] = {}
    for answer, _ in answers:
        counts[answer] = counts.get(answer, 0) + 1
    runs = sum(number for _, number in answers) / searches
    return {"rate": rate, "searches": searches, "answers": counts, "mean_runs": round(runs)}


def render_simulation(path: Path) -> list[str]:
    """One row per rate."""
    names = ("exact", "incomplete, says so", "incomplete", "no answer", "wrong cause")
    rows = [
        [
            f"{100 * row['rate']:g}%",
            *(share(row["answers"].get(name, 0), row["searches"]) for name in names),
            str(row["mean_runs"]),
        ]
        for row in json.loads(path.read_text(encoding="utf-8"))["rows"]
    ]
    headers = ["Rare cause shows in", *names, "Mean runs"]
    return ["## Simulated searches with a rare cause", "", *table_lines(headers, rows)]


def main() -> None:
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(simulate, RATES))
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    payload = {"whydiverge": __version__, "python": sys.version.split()[0], "rows": rows}
    RESULTS.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    print("\n".join(render_simulation(RESULTS)))


if __name__ == "__main__":
    main()
