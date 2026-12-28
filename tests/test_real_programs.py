"""Kinds of programs that people run every day: test suites, packages, crashes, C code."""

import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from tests.conftest import Runner, text
from whydiverge import attribution
from whydiverge.attribute import Attributor
from whydiverge.attribution import Attribution, Settings
from whydiverge.compare import compare
from whydiverge.findings import CAUSE, judge, scan_program
from whydiverge.runner import RunSpec

FAST = Settings(pairs=5, max_pairs=5, search_pairs=3, baseline_pairs=4, witness_attempts=8, jobs=3)
Start = Callable[..., tuple[Attribution, list[str]]]
# Ends the process at once, without any clean-up by Python.
KILL = "import faulthandler\nfaulthandler._sigsegv()\n"


@pytest.fixture
def attribute(tmp_path: Path, project: Callable[..., Path]) -> Start:
    """Attribute ``python <arguments>`` and return the result and the lines it blames."""

    def start(*arguments: str, **files: str) -> tuple[Attribution, list[str]]:
        spec = RunSpec((sys.executable, *arguments), project(**files))
        result = Attributor(spec, tmp_path / "out", FAST).run()
        judged = judge(scan_program(spec), result)
        blamed = [f"{j.finding.file}:{j.finding.line}" for j in judged if j.status == CAUSE]
        return result, blamed

    return start


def test_flaky_pytest_test(attribute: Start) -> None:
    source = """\
    import random
    def pick():
        return random.randrange(1000)
    def test_steady():
        assert True
    def test_flaky():
        assert pick() == -1
    """
    # Twice quiet: pytest prints no duration, which would differ by itself.
    result, blamed = attribute("-m", "pytest", "-qq", "-p", "no:cacheprovider", test_it=source)
    assert result.status == attribution.EXPLAINED
    assert "rng" in result.controls
    assert blamed == ["test_it.py:3"]


def test_duration_that_pytest_prints_is_blamed_on_the_clock(attribute: Start) -> None:
    source = "import time\ndef test_slow():\n    time.sleep(0.02)\n"
    result, blamed = attribute("-m", "pytest", "-q", "-p", "no:cacheprovider", test_it=source)
    assert result.controls in ([], ["clock"])
    assert blamed == []


def test_flaky_unittest_test(attribute: Start) -> None:
    source = """\
    import unittest, uuid
    class Test(unittest.TestCase):
        def test_flaky(self):
            self.assertEqual(str(uuid.uuid4()), "")
    """
    result, blamed = attribute("-m", "unittest", "-q", "test_it", test_it=source)
    assert "entropy" in result.controls
    assert blamed == ["test_it.py:4"]


def test_package_started_with_m(attribute: Start, project: Callable[..., Path]) -> None:
    work = "import random\ndef go():\n    print(random.random())\n"
    package = project(tool__work=work) / "tool"
    (package / "__init__.py").touch()
    (package / "__main__.py").write_text("from tool.work import go\ngo()\n")
    result, blamed = attribute("-m", "tool")
    assert result.controls == ["rng"]
    assert blamed == ["tool/work.py:3"]


def test_code_that_libraries_generate_is_not_the_program(attribute: Start) -> None:
    """``dataclasses`` compiles code with the same file name as ``python -c`` has."""
    helper = """\
    import dataclasses
    for size in {"a", "bb", "ccc", "dddd", "eeeee", "ffffff"}:
        names = [f"x{number}" for number in range(len(size))]
        dataclasses.make_dataclass("Made", names, module=__name__)(*names)
    """
    command = (
        "import sys; sys.path.append('site-packages'); import lib, random; print(random.random())"
    )
    result, _ = attribute("-c", command, main="", **{"site-packages__lib": helper})
    assert result.controls == ["rng"]


def test_program_that_is_killed_by_a_crash(attribute: Start) -> None:
    source = f"import random\nprint(random.random(), flush=True)\n{KILL}"
    result, blamed = attribute("main.py", main=source)
    assert result.controls == ["rng"]
    assert blamed == ["main.py:2"]
    assert result.warning is not None


def test_crash_loses_the_last_events_but_is_no_difference(run: Runner) -> None:
    source = f"import threading\nt = threading.Thread(target=print)\nt.start()\nt.join()\n{KILL}"
    first, second = run(source), run(None)
    assert first.exit_code not in (0, None)
    assert first.trace is not None
    assert not first.trace.finished
    assert compare(first, second).under("behaviour") is None


def test_program_gets_no_input(run: Runner) -> None:
    source = """\
    import sys
    print(repr(sys.stdin.read()))
    try:
        input("name? ")
    except EOFError:
        print("no input")
    """
    assert text(run(source)) == "''\nname? no input"


def test_output_that_is_not_text(run: Runner) -> None:
    source = "import random, sys\nsys.stdout.buffer.write(bytes([0, 255, random.randrange(256)]))\n"
    assert run(source).stdout.startswith(b"\x00\xff")
    assert run(None, "rng").stdout == run(None, "rng").stdout


def test_large_output(run: Runner) -> None:
    source = "import random\nprint('line\\n' * 200_000)\nprint(random.random())\n"
    found = compare(run(source, trace="control"), run(None, trace="control"))
    assert found.output is not None
    assert found.output.where == "stdout line 200002"
