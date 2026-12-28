"""Attribution on small programs, with few runs to stay fast."""

import json
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from whydiverge import attribution
from whydiverge.attribute import Attributor
from whydiverge.attribution import Attribution, Settings
from whydiverge.findings import CAUSE, NO_CONTROL, NOT_NEEDED, NOT_RUN, judge, scan_program
from whydiverge.report.html import render
from whydiverge.report.terminal import attribution_text
from whydiverge.runner import RunSpec

FAST = Settings(pairs=5, max_pairs=5, search_pairs=3, baseline_pairs=3, witness_attempts=5, jobs=3)
# Every 9th run is special. Later runs see what the few runs of the search cannot.
COUNTED = """\
from pathlib import Path
log = Path("runs.txt")
count = len(log.read_text()) if log.exists() else 0
log.write_text("x" * (count + 1))
special = count % 9 == 8
import random, uuid
"""
RARE = Settings(pairs=2, max_pairs=10, search_pairs=1, baseline_pairs=1, witness_attempts=5)
Attribute = Callable[..., tuple[Attribution, dict[int, str]]]


@pytest.fixture
def attribute(tmp_path: Path, project: Callable[..., Path]) -> Attribute:
    def start(source: str, settings: Settings = FAST) -> tuple[Attribution, dict[int, str]]:
        spec = RunSpec((sys.executable, "main.py"), project(main=source))
        result = Attributor(spec, tmp_path / "out", settings).run()
        judged = judge(scan_program(spec), result)
        return result, {item.finding.line: item.status for item in judged}

    return start


def test_two_causes_and_a_decoy(attribute: Attribute) -> None:
    result, lines = attribute(
        """\
        import random, time, uuid
        start = time.time()
        print(random.random())
        print(uuid.uuid4())
        if len(str(start)) == 0:
            print(time.time())
        """
    )
    assert result.status == attribution.EXPLAINED
    assert result.controls == ["rng", "entropy"]
    assert lines == {2: NOT_NEEDED, 3: CAUSE, 4: CAUSE, 6: NOT_RUN}
    assert result.causes[0].evidence is not None
    assert result.causes[0].evidence["value"]["where"] == "main.py:3"


def test_only_the_needed_call_site_is_named(attribute: Attribute) -> None:
    result, lines = attribute(
        """\
        import time
        a = time.time_ns()
        b = time.time_ns()
        print(b)
        """
    )
    assert result.causes[0].sites == ["main.py:3"]
    assert lines == {2: NOT_NEEDED, 3: CAUSE}


def test_repeatable_program(attribute: Attribute) -> None:
    result, _ = attribute("import time\nt = time.time()\nprint(1)\n")
    assert result.status == attribution.NO_DIVERGENCE
    assert result.causes == []
    assert result.ruled_out is not None


def test_uncontrolled_cause_leaves_a_residual(attribute: Attribute) -> None:
    result, lines = attribute(
        """\
        import os, random
        print(random.random())
        print("pid", os.getpid())
        """
    )
    assert result.status == attribution.PARTIAL
    assert result.controls == ["rng"]
    assert result.residual == ["output@stdout line 2"]
    assert lines[3] == NO_CONTROL


def test_only_uncontrolled_causes(attribute: Attribute) -> None:
    result, _ = attribute("import os\nprint(os.getpid())\n")
    assert result.status == attribution.UNEXPLAINED
    assert result.causes == []


def test_divergence_that_is_too_rare_is_not_blamed_on_missing_controls(
    attribute: Attribute,
) -> None:
    """The output differs in run 12 only: after the baseline, before the controlled runs."""
    result, _ = attribute(
        """\
        from pathlib import Path
        log = Path("runs.txt")
        count = len(log.read_text()) if log.exists() else 0
        log.write_text("x" * (count + 1))
        print("odd" if count == 11 else "even")
        """,
        replace(FAST, jobs=1),
    )
    assert result.causes == []
    assert result.status == attribution.TOO_RARE
    text = attribution_text(result, [])
    assert "too rare to attribute with 5 pairs of runs" in text
    assert "no control changes" not in text


def test_rare_cause_next_to_a_frequent_one_is_found(attribute: Attribute) -> None:
    """0.844... is what the controlled generator returns, so only the free one can differ."""
    source = COUNTED + (
        "print(uuid.uuid4())\nnumber = random.random()\n"
        "print(number if special else 0.8444218515250481)\n"
    )
    result, lines = attribute(source, RARE)
    assert result.controls == ["rng", "entropy"]
    assert result.status == attribution.EXPLAINED
    assert (lines[7], lines[8]) == (CAUSE, CAUSE)
    assert result.confirmed is not None and result.confirmed["runs"] >= 20
    few, _ = attribute(source, replace(RARE, max_pairs=1))
    assert few.checked_pairs == 2


def test_rare_difference_that_no_control_removes_is_reported(attribute: Attribute) -> None:
    source = COUNTED + "print(random.random())\nprint('odd' if special else 'even')\n"
    result, _ = attribute(source, RARE)
    assert result.controls == ["rng"]
    assert result.status == attribution.PARTIAL
    assert result.residual == ["output@stdout line 2"]
    assert any(note.startswith("a rare difference appeared only in run") for note in result.notes)


def test_cause_inside_a_child_process(attribute: Attribute) -> None:
    source = """\
        import random, subprocess, sys
        def pick():
            return random.randrange(10**6)
        if len(sys.argv) > 1:
            number = pick()
            while number % 7:
                number += 1
        else:
            subprocess.run([sys.executable, "main.py", "child"], check=True)
        """
    result, lines = attribute(source)
    assert result.controls == ["rng"]
    assert result.status == attribution.EXPLAINED
    assert result.causes[0].sites == ["main.py:3"]
    assert lines[3] == CAUSE
    assert result.causes[0].evidence is not None
    assert result.causes[0].evidence["value"]["stream"] == "[main/process@main.py:9#0] main"


def test_program_that_always_hangs(attribute: Attribute) -> None:
    settings = Settings(pairs=2, max_pairs=2, search_pairs=1, baseline_pairs=1, timeout=1.5)
    result, _ = attribute("import threading\nthreading.Event().wait()\n", settings)
    assert result.status == attribution.UNEXPLAINED
    assert "timeout" in result.notes[0]


def test_program_that_fails_in_every_run_is_reported(attribute: Attribute) -> None:
    result, _ = attribute("import a_package_that_is_not_installed\n")
    assert result.status == attribution.NO_DIVERGENCE
    warning = "warning: the program failed in every run without controls (exit status 1)"
    assert warning in attribution_text(result, [])
    assert "failed in every run" in render(result, [])


def test_causes_of_a_program_that_always_fails_come_with_the_warning(attribute: Attribute) -> None:
    result, _ = attribute("import random\nprint(random.random())\nraise SystemExit(3)\n")
    assert result.controls == ["rng"]
    assert "(exit status 3)" in attribution_text(result, [])


@pytest.mark.parametrize("codes", [[0, 0], [0, 1], [None, None], [1, None]])
def test_no_warning_if_a_run_worked_or_timed_out(codes: list[int | None]) -> None:
    baseline = {"exit_codes": codes, "diverged": 0, "compared": 1}
    settings = {"pairs": 1, "max_pairs": 1}
    result = Attribution(attribution.NO_DIVERGENCE, ["x"], baseline, 0.0, (0.0, 1.0), settings)
    assert "warning" not in attribution_text(result, [])


def test_interrupted_attribution_continues_from_the_journal(
    attribute: Attribute, tmp_path: Path
) -> None:
    source = "import random\nprint(random.random())\n"
    first, _ = attribute(source)
    lines = {path: path.read_text() for path in (tmp_path / "out").glob("*.jsonl")}
    assert lines
    again, _ = attribute(source)
    assert again.controls == first.controls
    assert again.runs <= first.runs + 2 * FAST.witness_attempts


def test_result_survives_json(attribute: Attribute) -> None:
    result, _ = attribute("import random\nprint(random.random())\n")
    copy = Attribution.from_dict(json.loads(json.dumps(result.to_dict())))
    assert json.dumps(copy.to_dict()) == json.dumps(result.to_dict())
