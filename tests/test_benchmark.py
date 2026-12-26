"""The benchmark's ground truth and the numbers computed from its results."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from benchmark.reach_experiment import PROGRAMS, render_reach
from benchmark.summary import finding_quality, location_quality, render, set_quality, summarise
from benchmark.systems_summary import render_systems
from benchmark.truth import Program, load_programs
from benchmark.workspace import read_rows, run_all


def finding(line: str, category: str, status: str, true_cause: bool) -> dict[str, Any]:
    return {
        "line": line,
        "category": category,
        "confidence": "high",
        "status": status,
        "true_cause": true_cause,
    }


def test_benchmark_meets_its_specification() -> None:
    programs = load_programs()
    assert len(programs) >= 40
    for control in ("clock", "rng", "entropy", "hashseed", "dirorder", "threads", "identity"):
        assert sum(p.group == "s" and p.expected == {control} for p in programs) >= 3, control
    sizes = {"s": 1, "d": 2, "t": 3, "n": 0}
    for program in programs:
        assert len(program.expected) == sizes[program.group], program.name


def test_wrapper_programs_have_all_their_files() -> None:
    program = load_programs("s_rng_wrapper")[0]
    assert [file.name for file in program.files] == ["backoff.py", "main.py"]
    assert program.causes == {("backoff.py", 6): "rng"}


def test_reach_programs_have_a_ground_truth() -> None:
    programs = load_programs(folder=PROGRAMS)
    assert len(programs) == 8
    for program in programs:
        assert len(program.expected) == {"s": 1, "d": 2}[program.group], program.name


def test_reach_table_marks_wrong_and_missing_results(tmp_path: Path) -> None:
    """A race of processes is right only if it stays open, a failure is never hidden."""
    folder = tmp_path / "linux"
    folder.mkdir()

    def row(name: str, found: list[str], status: str) -> dict[str, Any]:
        expected = ["threads"] if name == "s_child_order" else ["rng"]
        result = {"status": status, "runs": 9}
        return {"program": name, "expected": expected, "found": found, "attribution": result}

    saved = [
        row("s_numpy_global", ["rng"], "explained"),
        row("s_rare_branch", ["clock"], "explained"),
        row("s_child_order", [], "unexplained"),
        {"program": "s_child_pool", "error": "OSError: boom"},
    ]
    lines = [json.dumps(item) for item in ({"config": {}}, *saved)]
    (folder / "1.2.0.jsonl").write_text("\n".join(lines), encoding="utf-8")
    text = "\n".join(render_reach(folder))
    assert "| s_numpy_global | rng | right: rng, explained, 9 runs |" in text
    assert "| s_rare_branch | rng | wrong: clock, explained, 9 runs |" in text
    assert "| s_child_order | no control | right: none, unexplained, 9 runs |" in text
    assert "| s_child_pool | entropy | failed: OSError: boom |" in text
    assert "| s_child_random | rng | not run |" in text


def test_precision_and_recall() -> None:
    program = Program("s_x", [], "s_x.py", causes={("s_x.py", 1): "rng", ("s_x.py", 2): "clock"})
    row = {
        "program": "s_x",
        "findings": [
            finding("s_x.py:1", "rng", "cause", True),
            finding("s_x.py:2", "clock", "not needed", True),
            finding("s_x.py:3", "clock", "cause", False),
            finding("s_x.py:4", "clock", "not executed", False),
        ],
    }
    table = finding_quality([row], {"s_x": program})
    assert (table["scan, all findings"]["precision"], table["scan, all findings"]["recall"]) == (
        0.5,
        1.0,
    )
    assert table["scan + attribute"]["precision"] == 0.5
    assert table["scan + attribute"]["recall"] == 0.5


def test_no_findings_is_not_a_division_by_zero() -> None:
    table = finding_quality([], {})
    assert table["scan + attribute"]["precision"] is None


def test_false_alarms_are_counted() -> None:
    quiet = {"control": None, "output": False, "exit": False, "hung": False}
    pairs = [
        {**quiet, "first": None, "output_baseline": None},
        {**quiet, "first": None, "output_baseline": None, "output": True},
    ]
    table = location_quality([{"program": "n_x", "pairs": pairs}])
    assert table["false alarms on decoys"] == {"pairs": 2, "behaviour_differs": 1}


def test_wrong_sets_are_listed_and_not_hidden() -> None:
    row = {
        "program": "d_x",
        "expected": ["clock", "rng"],
        "found": ["clock", "threads"],
        "attribution": {"status": "explained", "runs": 100},
    }
    table = set_quality([row], {"d_x": Program("d_x", [], "d_x.py")}, "linux")
    assert table["two causes"] == {"programs": 1, "exact": 0, "extra": 1, "missing": 1}
    assert table["not exact"][0]["marked_uncontrolled"] is False


def test_failed_programs_stay_in_the_results(tmp_path: Path) -> None:
    calls = []

    def work(program: Program) -> dict[str, Any]:
        calls.append(program.name)
        if program.name == "bad":
            raise RuntimeError("boom")
        return {"seeded": 1, "missed": [], "findings": 1}

    programs = [Program(name, [], "x.py") for name in ("bad", "good")]
    path = tmp_path / "scan.jsonl"
    run_all(path, {"a": 1}, programs, work, jobs=1)
    run_all(path, {"a": 1}, programs, work, jobs=1)
    assert sorted(calls) == ["bad", "good"]
    assert len(read_rows(path)) == 2
    summary = summarise(tmp_path)
    assert summary["failed"][0]["program"] == "bad"
    assert "RuntimeError: boom" in render(summary)
    with pytest.raises(SystemExit, match="other settings"):
        run_all(path, {"a": 2}, programs, work, jobs=1)


def test_output_baseline_names_the_printing_line(tmp_path: Path) -> None:
    script = tmp_path / "main.py"
    script.write_text("print('a')\nprint('b\\nc')\n\nprint('d', end='')\n")
    recorder = Path(__file__).parents[1] / "benchmark" / "print_lines.py"
    command = [sys.executable, str(recorder), "main.py", str(tmp_path / "out.json")]
    subprocess.run(command, cwd=tmp_path, check=True)
    payload = json.loads((tmp_path / "out.json").read_text())
    assert payload["lines"] == ["a", "b", "c", "d"]
    assert payload["places"] == ["main.py:1", "main.py:2", "main.py:2", "main.py:4"]


def test_system_table_shows_the_residual(tmp_path: Path) -> None:
    result = {
        "status": "partly explained",
        "causes": [{"control": "clock", "sites": ["a.py:1"], "all_sites": ["a.py:1", "a.py:2"]}],
        "residual": ["transport.py:240"],
        "full": {"diverged": 3, "compared": 57},
        "runs": 400,
        "uncovered": ["ctypes"],
    }
    rates = {
        "untraced": {"differing": {"output": 28}, "intervals": {"output": [0.8, 1]}, "pairs": 29}
    }
    data = {
        "commit": "6962777a95c3cf16",
        "rates": rates,
        "attribution": {
            "behaviour": {"result": result, "finding_counts": {"cause": 2, "not needed": 9}}
        },
    }
    folder = tmp_path / "systems" / "win32"
    folder.mkdir(parents=True)
    (folder / "raft.json").write_text(json.dumps(data))
    (folder / "checks").mkdir()
    check = {"queue, order": {"runs": 58, "different": 9, "most_common": 38}}
    (folder / "checks" / "plain.json").write_text(json.dumps(check))
    text = render_systems(tmp_path)
    assert "### Checks without whydiverge on `win32`" in text
    assert "| queue, order | 58 | 9 | 38 |" in text
    assert "28 of 29 (96.6%), interval 80 to 100% | not measured" in text
    assert "clock (1 of 2 call sites) | `transport.py:240` | 3 of 57 | 400" in text
    assert "| behaviour | 2 | 9 | 0 | 0 |" in text
    assert "Not covered: ctypes" in text


def test_no_saved_systems_is_an_empty_section(tmp_path: Path) -> None:
    assert render_systems(tmp_path).strip() == "## Real systems"
