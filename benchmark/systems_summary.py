"""Tables for the real systems and the simulator baselines."""

import json
from pathlib import Path
from typing import Any

from benchmark.summary import share, table_lines

STATUSES = ("cause", "not needed", "no control", "not executed")


def _cell(row: dict[str, Any], oracle: str) -> str:
    if oracle not in row["differing"]:
        return "not measured"
    low, high = row["intervals"][oracle]
    counted = share(row["differing"][oracle], row["pairs"])
    return f"{counted}, interval {100 * low:.0f} to {100 * high:.0f}%"


def render_case(name: str, platform: str, data: dict[str, Any]) -> list[str]:
    """Before and after, causes and residual of one system."""
    lines = [f"### {name} on `{platform}`", "", f"Commit `{data['commit'][:12]}`.", ""]
    rows = [
        [label, _cell(row, "output"), _cell(row, "behaviour")]
        for label, row in data["rates"].items()
    ]
    headers = ["Setting", "Pairs whose output differs", "Pairs whose behaviour differs"]
    lines += table_lines(headers, rows)
    rows = []
    for oracle, item in data["attribution"].items():
        result = item["result"]
        needed = [
            f"{cause['control']} ({len(cause['sites'])} of {len(cause['all_sites'])} call sites)"
            if cause["all_sites"]
            else cause["control"]
            for cause in result["causes"]
        ]
        full = result["full"] or {}
        rows.append(
            [
                oracle,
                result["status"],
                ", ".join(needed) or "none",
                "; ".join(f"`{place}`" for place in result["residual"]) or "none",
                f"{full.get('diverged', 0)} of {full.get('compared', 0)}",
                str(result["runs"]),
            ]
        )
    headers = [
        "Compared", "Result", "Needed controls", "Residual, first at",
        "Residual runs, all controls", "Program runs",
    ]  # fmt: skip
    lines += table_lines(headers, rows)
    rows = [
        [oracle, *(str(item["finding_counts"].get(status, 0)) for status in STATUSES)]
        for oracle, item in data["attribution"].items()
        if "finding_counts" in item
    ]
    if rows:
        lines += table_lines(["Static findings, compared by", *STATUSES], rows)
    uncovered = data["attribution"]["behaviour"]["result"]["uncovered"]
    lines += [f"Not covered: {', '.join(uncovered) or 'nothing reported'}", ""]
    return lines


def render_simulators(data: dict[str, Any]) -> list[str]:
    """What simloom does with the same asyncio system."""
    lines = ["### simloom on the same asyncio program", ""]
    rows = [
        [name, row["status"], str(row["distinct_outputs"]), row["detail"]]
        for name, row in data["cases"].items()
    ]
    headers = ["Case", "Result", f"Different outputs in {data['runs']} runs", "Detail"]
    return lines + table_lines(headers, rows)


def render_checks(platform: str, data: dict[str, Any]) -> list[str]:
    """Different results of plain runs, counted without the tool."""
    lines = [f"### Checks without whydiverge on `{platform}`", ""]
    rows = [
        [name, str(row["runs"]), str(row["different"]), str(row["most_common"])]
        for name, row in data.items()
    ]
    return lines + table_lines(["Program", "Runs", "Different results", "Most common result"], rows)


def render_systems(results: Path) -> str:
    """All saved system results."""
    lines = ["## Real systems", ""]
    for folder in sorted((results / "systems").glob("*")):
        for file in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            data = json.loads(file.read_text(encoding="utf-8"))
            lines += render_case(file.stem, folder.name, data)
        checks = folder / "checks" / "plain.json"
        if checks.is_file():
            lines += render_checks(folder.name, json.loads(checks.read_text(encoding="utf-8")))
    comparison = results / "baselines" / "simloom_kademlia.json"
    if comparison.is_file():
        lines += render_simulators(json.loads(comparison.read_text(encoding="utf-8")))
    return "\n".join(lines)
