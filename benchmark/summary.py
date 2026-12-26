"""Turns saved results into the numbers and tables of the documentation."""

import json
import statistics
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from benchmark.truth import Program, load_programs
from benchmark.workspace import read_rows

Row = dict[str, Any]
GROUPS = {"s": "one cause", "d": "two causes", "t": "three causes", "n": "decoys only"}


def share(part: int, whole: int) -> str:
    """``3 of 4 (75.0%)``."""
    return f"{part} of {whole} ({100 * part / whole:.1f}%)" if whole else "none"


def _covered(program: Program, findings: Iterable[Row]) -> int:
    lines = {(item["line"], item["category"]) for item in findings}
    return sum((f"{file}:{line}", c) in lines for (file, line), c in program.causes.items())


def finding_quality(rows: list[Row], programs: dict[str, Program]) -> dict[str, Any]:
    """RQ1: precision and recall of reported lines, for several reporters."""
    reporters: dict[str, Callable[[Row], bool]] = {
        "scan, all findings": lambda _: True,
        "scan, high confidence only": lambda f: f["confidence"] == "high",
        "scan + attribute": lambda f: f["status"] == "cause",
    }
    table = {}
    total = sum(len(programs[row["program"]].causes) for row in rows)
    for name, chosen in reporters.items():
        reported = correct = found = 0
        for row in rows:
            kept = [finding for finding in row["findings"] if chosen(finding)]
            reported += len(kept)
            correct += sum(finding["true_cause"] for finding in kept)
            found += _covered(programs[row["program"]], kept)
        table[name] = {
            "reported": reported,
            "correct": correct,
            "precision": correct / reported if reported else None,
            "found": found,
            "causes": total,
            "recall": found / total if total else None,
        }
    return table


def location_quality(rows: list[Row]) -> dict[str, Any]:
    """RQ2: how often the first reported difference is on a right line, by group."""
    table: dict[str, Any] = {}
    for prefix, label in GROUPS.items():
        chosen = [row for row in rows if row["program"][0] == prefix]
        for method, key in (("whydiverge", "first"), ("output diff", "output_baseline")):
            scored = [pair[key] for row in chosen for pair in row["pairs"] if pair[key]]
            distances = [item["distance"] for item in scored if item["distance"] is not None]
            table[f"{label} / {method}"] = {
                "programs": len(chosen),
                "pairs": sum(len(row["pairs"]) for row in chosen),
                "differing": len(scored),
                "correct": sum(item["correct"] for item in scored),
                "mean_distance": statistics.mean(distances) if distances else None,
            }
    decoys = [pair for row in rows if row["program"][0] == "n" for pair in row["pairs"]]
    table["false alarms on decoys"] = {
        "pairs": len(decoys),
        "behaviour_differs": sum(
            bool(p["control"] or p["output"] or p["exit"] or p["hung"]) for p in decoys
        ),
    }
    return table


def set_quality(rows: list[Row], programs: dict[str, Program], platform: str) -> dict[str, Any]:
    """RQ3: does the minimal set equal the seeded one?"""
    table: dict[str, Any] = {}
    for prefix, label in GROUPS.items():
        chosen = [row for row in rows if row["program"][0] == prefix]
        table[label] = {
            "programs": len(chosen),
            "exact": sum(row["expected"] == row["found"] for row in chosen),
            "extra": sum(len(set(row["found"]) - set(row["expected"])) for row in chosen),
            "missing": sum(len(set(row["expected"]) - set(row["found"])) for row in chosen),
        }
    table["not exact"] = [
        {
            "program": row["program"],
            "expected": row["expected"],
            "found": row["found"],
            "status": row["attribution"]["status"],
            "marked_uncontrolled": platform in programs[row["program"]].uncontrolled_on,
        }
        for row in rows
        if row["expected"] != row["found"]
    ]
    attributed = [row["attribution"] for row in rows if row["program"][0] != "n"]
    runs = [item["runs"] for item in attributed]
    table["runs"] = {
        "median": statistics.median(runs) if runs else None,
        "min": min(runs, default=None),
        "max": max(runs, default=None),
    }
    return table


def summarise(folder: Path) -> dict[str, Any]:
    """All tables of one platform. Failed programs are listed, never dropped."""
    programs = {program.name: program for program in load_programs()}
    summary: dict[str, Any] = {"platform": folder.name, "failed": []}
    parts: dict[str, list[Row]] = {}
    for name in ("scan", "localise", "attribute"):
        rows = read_rows(folder / f"{name}.jsonl")
        summary["failed"] += [
            {"experiment": name, "program": row["program"], "error": row["error"]}
            for row in rows
            if "error" in row
        ]
        parts[name] = [row for row in rows if "error" not in row]
    if parts["scan"]:
        seeded = sum(row["seeded"] for row in parts["scan"])
        missed = [line for row in parts["scan"] for line in row["missed"]]
        summary["scan"] = {"seeded": seeded, "missed": missed}
    if parts["localise"]:
        summary["location"] = location_quality(parts["localise"])
    if parts["attribute"]:
        summary["findings"] = finding_quality(parts["attribute"], programs)
        summary["sets"] = set_quality(parts["attribute"], programs, folder.name)
    for name in ("overhead", "overhead-1.1.0", "probe"):
        file = folder / f"{name}.json"
        if file.is_file():
            summary[name] = json.loads(file.read_text(encoding="utf-8"))["results"]
    return summary


def table_lines(headers: list[str], rows: list[list[str]]) -> list[str]:
    """A Markdown table."""
    lines = [headers, ["---"] * len(headers), *rows]
    return ["| " + " | ".join(line) + " |" for line in lines] + [""]


def _percent(value: float | None) -> str:
    return "n/a" if value is None else f"{100 * value:.1f}%"


def render(summary: dict[str, Any]) -> str:
    """Markdown tables for one platform."""
    failed = summary["failed"]
    lines = [f"## Benchmark on `{summary['platform']}`", "", f"Failed programs: {len(failed)}", ""]
    lines += [f"- {i['experiment']} / {i['program']}: {i['error']}" for i in failed]
    if "scan" in summary:
        seeded, missed = summary["scan"]["seeded"], summary["scan"]["missed"]
        lines += [f"Seeded source lines found: {share(seeded - len(missed), seeded)}", ""]
    if "findings" in summary:
        lines += _render_findings(summary["findings"])
    if "location" in summary:
        lines += _render_location(dict(summary["location"]))
    if "sets" in summary:
        lines += _render_sets(summary["sets"])
    return "\n".join(lines + _costs(summary))


def _render_findings(findings: dict[str, Any]) -> list[str]:
    rows = [
        [
            name,
            str(row["reported"]),
            f"{_percent(row['precision'])} ({row['correct']})",
            f"{_percent(row['recall'])} ({row['found']} of {row['causes']})",
        ]
        for name, row in findings.items()
    ]
    title = ["### RQ1: which reported lines are causes", ""]
    return title + table_lines(["Reporter", "Reported lines", "Precision", "Recall"], rows)


def _render_location(location: dict[str, Any]) -> list[str]:
    alarms = location.pop("false alarms on decoys")
    rows = [
        [
            f"{name} ({row['programs']})",
            f"{row['differing']} of {row['pairs']}",
            share(row["correct"], row["differing"]),
            "n/a" if row["mean_distance"] is None else f"{row['mean_distance']:.2f}",
        ]
        for name, row in location.items()
        if not name.startswith("decoys")
    ]
    headers = ["Programs / method", "Differing pairs", "Right line", "Mean distance in lines"]
    differs = share(alarms["behaviour_differs"], alarms["pairs"])
    return [
        "### RQ2: is the first reported difference on a right line",
        "",
        *table_lines(headers, rows),
        f"Decoy-only programs, pairs whose behaviour differed: {differs}",
        "",
    ]


def _render_sets(sets: dict[str, Any]) -> list[str]:
    rows = [
        [label, share(row["exact"], row["programs"]), str(row["extra"]), str(row["missing"])]
        for label, row in sets.items()
        if label in GROUPS.values()
    ]
    lines = ["### RQ3: does the minimal control set equal the seeded one", ""]
    lines += table_lines(["Programs", "Exact set", "Extra controls", "Missing controls"], rows)
    for item in sets["not exact"]:
        known = ", marked in advance as not controllable here"
        lines.append(
            f"- Not exact: `{item['program']}` expected {item['expected']}, found {item['found']}, "
            f"reported as {item['status']}{known if item['marked_uncontrolled'] else ''}"
        )
    runs = sets["runs"]
    spread = f"median {runs['median']:g}, from {runs['min']} to {runs['max']}"
    return [*lines, "", f"Program runs per attribution, programs with causes: {spread}", ""]


def _costs(summary: dict[str, Any]) -> list[str]:
    lines = []
    if "overhead" in summary:
        lines += ["### RQ4: cost of tracing, as a multiple of the untraced time", ""]
        lines += _render_overhead(summary["overhead"])
    if "overhead-1.1.0" in summary:
        lines += ["### The same measurement with version 1.1.0, right after", ""]
        lines += _render_overhead(summary["overhead-1.1.0"])
    if "probe" in summary:
        lines += ["### Does tracing change how often the output differs", ""]
        modes = ("none", "off", "control", "values")
        rows = [
            [name, *(_probe_cell(row[mode]) for mode in modes)]
            for name, row in summary["probe"].items()
        ]
        headers = ["Program", "Untraced", "Controls only", "Control flow", "Control flow + values"]
        lines += table_lines(headers, rows)
    return lines


def _render_overhead(results: dict[str, Any]) -> list[str]:
    rows = [
        [
            name,
            f"{1000 * row['median_seconds']['none']:.0f} ms",
            *(f"{row['slowdown'][mode]:.2f}x" for mode in ("off", "control", "values")),
        ]
        for name, row in results.items()
    ]
    headers = ["Workload", "Untraced", "Controls only", "Control flow", "Control flow + values"]
    return table_lines(headers, rows)


def _probe_cell(cell: Row) -> str:
    low, high = cell["interval"]
    rate = cell["differing"] / cell["pairs"]
    return f"{100 * rate:.0f}% ({100 * low:.0f} to {100 * high:.0f})"
