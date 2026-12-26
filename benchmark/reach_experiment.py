"""What version 1.2 can reach: NumPy, ctypes clocks, child processes, rare differences.

    python -m benchmark.reach_experiment

The file name holds the version of the tool. To measure an older version, put
its ``src`` folder on ``PYTHONPATH``.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from benchmark.experiments import attribute_row
from benchmark.summary import table_lines
from benchmark.truth import Program, load_programs
from benchmark.workspace import ROOT, read_rows, run_all
from whydiverge import __version__
from whydiverge.attribution import Settings

PROGRAMS = Path(__file__).parent / "reach"
RESULTS = ROOT / "results" / "reach" / sys.platform


def run(jobs: int, folder: Path = RESULTS) -> None:
    """Attribute every program with the installed version of the tool."""
    config = {"experiment": "reach", "settings": json.loads(json.dumps(vars(Settings())))}
    path = folder / f"{__version__}.jsonl"
    run_all(path, config, load_programs(folder=PROGRAMS), attribute_row, jobs)


def _cell(row: dict[str, Any] | None, program: Program, platform: str) -> str:
    if row is None:
        return "not run"
    if "error" in row:
        return f"failed: {row['error']}"
    result = row["attribution"]
    found = ", ".join(row["found"]) or "none"
    if platform in program.uncontrolled_on:
        right = result["status"] != "explained" and not row["found"]
    else:
        right = result["status"] == "explained" and row["found"] == row["expected"]
    return f"{'right' if right else 'wrong'}: {found}, {result['status']}, {result['runs']} runs"


def render_reach(folder: Path) -> list[str]:
    """One row per program, one column per version of the tool."""
    versions = sorted(folder.glob("*.jsonl"), key=lambda path: path.stem)
    results = {path.stem: {row["program"]: row for row in read_rows(path)} for path in versions}
    rows = []
    for program in load_programs(folder=PROGRAMS):
        known = "no control" if folder.name in program.uncontrolled_on else ""
        expected = known or ", ".join(sorted(program.expected))
        cells = [_cell(row.get(program.name), program, folder.name) for row in results.values()]
        rows.append([program.name, expected, *cells])
    headers = ["Program", "Expected", *(f"Version {name}" for name in results)]
    return [f"### Reach on `{folder.name}`", "", *table_lines(headers, rows)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=2)
    run(parser.parse_args().jobs)
