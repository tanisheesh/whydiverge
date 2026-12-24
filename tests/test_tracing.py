"""Recording and comparing real runs."""

import sys
import time
from pathlib import Path

import pytest

from tests.conftest import Runner, text
from whydiverge.compare import compare
from whydiverge.runner import RunSpec, execute
from whydiverge.trace import CodeTable, TraceError, load


def test_same_program_gives_the_same_trace(run: Runner) -> None:
    source = "def f(n):\n    return n + 1\nfor i in range(3):\n    f(i)\n"
    result = compare(run(source), run(source))
    assert result.first is None


def test_first_different_value_and_step(run: Runner) -> None:
    source = """\
    import random
    x = random.random()
    y = 1
    if x < {limit}:
        y = 2
    print(y)
    """
    left, right = run(source.format(limit=-1)), run(source.format(limit=2))
    result = compare(left, right)
    assert result.value is not None
    assert result.value.where == "main.py:2"
    assert result.control is not None
    assert result.control.where == "main.py:4"
    assert result.output is not None
    assert result.output.where == "stdout line 1"


def test_exit_status_differs(run: Runner) -> None:
    result = compare(run("raise SystemExit(0)"), run("raise SystemExit(3)"))
    assert result.exit is not None
    assert (result.exit.left, result.exit.right) == ("0", "3")


def test_reused_folder_does_not_return_the_old_trace(tmp_path: Path) -> None:
    script = tmp_path / "main.py"
    spec = RunSpec((sys.executable, "main.py"), tmp_path, trace="values")
    script.write_text("value = 1\n")
    first = execute(spec, tmp_path / "scratch", CodeTable())
    script.write_text("value = 22\nother = 3\n")
    second = execute(spec, tmp_path / "scratch", CodeTable())
    assert first.trace is not None
    assert second.trace is not None
    assert len(second.trace.streams["main"].events) > len(first.trace.streams["main"].events)


def test_shared_list_is_blamed_on_the_line_that_reads_it(run: Runner) -> None:
    source = """\
    items = []
    def fill(n):
        items.append(n)
    fill({n})
    other = 1
    print(items)
    """
    result = compare(run(source.format(n=1)), run(source.format(n=2)))
    assert result.value is not None
    # The argument on line 2 differs first, and line 5 is never blamed.
    assert result.value.where == "main.py:2"


def test_threads_and_tasks_have_their_own_streams(run: Runner) -> None:
    result = run(
        """\
        import asyncio, threading
        async def job(n):
            await asyncio.sleep(0)
        async def main():
            await asyncio.gather(job(1), job(2))
        asyncio.run(main())
        t = threading.Thread(target=lambda: None)
        t.start(); t.join()
        """
    )
    assert result.trace is not None
    names = list(result.trace.streams)
    assert "main" in names
    assert sum("task:job@main.py:5" in name for name in names) == 2
    assert sum("thread@main.py:7" in name for name in names) == 1


def test_memory_addresses_in_output_are_ignored(run: Runner) -> None:
    source = "class A: pass\nkeep = [bytearray(n) for n in range({n})]\nprint(A())\n"
    result = compare(run(source.format(n=1)), run(source.format(n=900)))
    assert result.output is None


def test_detail_limit_still_notices_later_differences(run: Runner) -> None:
    source = "x = 0\nfor i in range(30000):\n    x += i\nif x == {x}:\n    x = 1\n"
    left = run(source.format(x=0), trace="control", max_events=5000)
    right = run(source.format(x=449985000), trace="control", max_events=5000)
    result = compare(left, right)
    assert result.control is not None
    assert "detail limit" in result.control.left


def test_timeout_is_reported_as_a_hang(run: Runner) -> None:
    started = time.monotonic()
    result = run("import time\nprint('x', flush=True)\ntime.sleep(60)\n", timeout=2.0)
    assert result.hung
    assert time.monotonic() - started < 20


def test_python_without_site_is_a_clear_error(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("print(1)\n")
    spec = RunSpec((sys.executable, "-I", "main.py"), tmp_path)
    with pytest.raises(TraceError, match="no trace was written"):
        execute(spec, tmp_path / "scratch")


def test_missing_command(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="no-such-command"):
        execute(RunSpec(("no-such-command",), tmp_path), tmp_path / "scratch")


def test_damaged_trace_file(tmp_path: Path) -> None:
    path = tmp_path / "trace.jsonl.gz"
    path.write_bytes(b"not a trace")
    with pytest.raises(TraceError, match="not a whydiverge trace"):
        load(path, CodeTable())


def test_program_behaves_the_same_when_traced(run: Runner) -> None:
    source = """\
    import sys, logging, collections
    logging.basicConfig(stream=sys.stdout, format="%(message)s")
    logging.warning("hello")
    def gen():
        try:
            yield 1
        finally:
            print("closed")
    g = gen(); next(g); g.close()
    try:
        {}["x"]
    except KeyError as e:
        print("caught", e)
    print(__name__, sys.argv)
    """
    assert text(run(source)) == text(run(source, trace="none"))
