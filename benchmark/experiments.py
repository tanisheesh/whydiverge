"""The benchmark experiments: scan, localise and attribute."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from benchmark.truth import Program, load_programs
from benchmark.workspace import RESULTS, ROOT, prepare, run_all
from whydiverge.attribute import Attributor
from whydiverge.attribution import Settings
from whydiverge.compare import Divergence, compare
from whydiverge.findings import judge, scan_program
from whydiverge.runner import RunSpec, execute
from whydiverge.trace import CodeTable

Place = tuple[str, int]
PAIRS = int(__import__("os").environ.get("P", Settings().pairs))


def _place(text: str) -> Place | None:
    file, _, line = text.rpartition(":")
    return (file, int(line)) if file and line.isdigit() else None


def _spec(program: Program, folder: Path, trace: str = "control") -> RunSpec:
    return RunSpec((sys.executable, program.entry), folder, trace=trace, timeout=30.0)


def scan_row(program: Program) -> dict[str, Any]:
    """Which seeded lines the scanner reports."""
    findings = scan_program(_spec(program, prepare(program, "scan")))
    seeded = {**program.causes, **program.decoys}
    missed = [
        f"{file}:{line} {control}"
        for (file, line), control in seeded.items()
        if not any(
            f.file == file and f.line <= line <= f.end_line and f.category == control
            for f in findings
        )
    ]
    return {"seeded": len(seeded), "missed": missed, "findings": len(findings)}


def _score(program: Program, place: Place | None) -> dict[str, Any]:
    distances = [
        abs(line - place[1]) for file, line in program.first_lines if place and file == place[0]
    ]
    return {
        "place": f"{place[0]}:{place[1]}" if place else None,
        "correct": place in program.first_lines,
        "distance": min(distances) if distances else None,
    }


def _score_divergence(program: Program, found: Divergence | None) -> dict[str, Any] | None:
    return None if found is None else _score(program, _place(found.where))


def _printed(folder: Path, program: Program, number: int) -> dict[str, Any]:
    target = folder / f"printed-{number}.json"
    script = str(Path(__file__).with_name("print_lines.py"))
    command = [sys.executable, script, program.entry, str(target)]
    subprocess.run(command, cwd=folder, check=True, timeout=30, stderr=subprocess.DEVNULL)
    payload: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
    target.unlink()
    return payload


def _output_baseline(folder: Path, program: Program) -> dict[str, Any] | None:
    left, right = (_printed(folder, program, number) for number in (0, 1))
    lines = (left["lines"], right["lines"])
    shared = min(map(len, lines))
    index = next((i for i in range(shared) if lines[0][i] != lines[1][i]), shared)
    if index == len(lines[0]) == len(lines[1]):
        return None
    places = left["places"] if index < len(lines[0]) else right["places"]
    return _score(program, _place(places[index]))


def localise_row(program: Program) -> dict[str, Any]:
    """First divergence of independent pairs, against comparing the outputs."""
    folder = prepare(program, "localise")
    table = CodeTable()
    pairs = []
    for _ in range(PAIRS):
        left, right = (
            execute(_spec(program, folder, "values"), folder / ".runs" / side, table)
            for side in ("a", "b")
        )
        found = compare(left, right)
        pairs.append(
            {
                "first": _score_divergence(program, found.first),
                "value": found.value.where if found.value else None,
                "control": found.control.where if found.control else None,
                "output": found.output is not None,
                "exit": found.exit is not None,
                "hung": left.hung or right.hung,
                "output_baseline": _output_baseline(folder, program),
            }
        )
    return {"pairs": pairs}


def attribute_row(program: Program) -> dict[str, Any]:
    """Full attribution, with the label that each static finding gets."""
    folder = prepare(program, "attribute")
    spec = _spec(program, folder)
    result = Attributor(spec, folder / ".runs", Settings()).run()
    judged = judge(scan_program(spec), result)
    findings = []
    for item in judged:
        lines = range(item.finding.line, item.finding.end_line + 1)
        findings.append(
            {
                "line": f"{item.finding.file}:{item.finding.line}",
                "category": item.finding.category,
                "confidence": item.finding.confidence,
                "status": item.status,
                "true_cause": any(
                    program.causes.get((item.finding.file, line)) == item.finding.category
                    for line in lines
                ),
            }
        )
    return {
        "expected": sorted(program.expected),
        "found": sorted(result.controls),
        "attribution": result.to_dict(),
        "findings": findings,
    }


_WORK = {"scan": scan_row, "localise": localise_row, "attribute": attribute_row}


def run(name: str, jobs: int, pattern: str = "", folder: Path = RESULTS) -> list[dict[str, Any]]:
    """Run one experiment, or finish one that was interrupted."""
    config = {"experiment": name, "pairs": PAIRS, "settings": vars(Settings())}
    config = json.loads(json.dumps(config))
    return run_all(folder / f"{name}.jsonl", config, load_programs(pattern), _WORK[name], jobs)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", choices=_WORK)
    parser.add_argument("--jobs", type=int, default=5)
    parser.add_argument("--only", default="", help="regular expression for the start of the name")
    parser.add_argument("--pilot", action="store_true", help="write to the scratch folder")
    args = parser.parse_args()
    folder = ROOT / ".whydiverge" / "pilot" if args.pilot else RESULTS
    run(args.experiment, args.jobs, args.only, folder)


if __name__ == "__main__":
    main()
