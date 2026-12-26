"""Child processes are traced and compared like the first process."""

import sys

import pytest

from tests.conftest import Runner, text
from whydiverge.compare import compare

SUBPROCESS = {
    "main": """
        import subprocess, sys
        def start(name): return subprocess.run([sys.executable, "worker.py", name], check=True)
        start("a"); start("b")
    """,
    "worker": """
        import random, sys
        def work():
            total = 0
            if sys.argv[1] == "b" and random.random() < 2:
                for _ in range(random.randrange(1, 10**6) % 997):
                    total += 1
            return total
        work()
    """,
}
POOL = """
    import multiprocessing, sys
    def job(n):
        return n * n
    def child(method):
        context = multiprocessing.get_context(method)
        for n in range(2):
            process = context.Process(target=job, args=(n,))
            process.start()
            process.join()
            assert process.exitcode == 0
    if __name__ == "__main__":
        child(sys.argv[1] if len(sys.argv) > 1 else "METHOD")
"""
METHODS = ["spawn"] if sys.platform == "win32" else ["spawn", "fork", "forkserver"]


def test_difference_in_a_child_process_is_found(run: Runner, project) -> None:  # type: ignore[no-untyped-def]
    project(**SUBPROCESS)
    left, right = run(), run()
    assert list(left.children) == ["main/process@main.py:3#0", "main/process@main.py:3#1"]
    found = compare(left, right)
    assert found.output is None
    assert found.value is not None and found.control is not None
    assert found.value.where in ("worker.py:5", "worker.py:6")
    assert found.control.where == "worker.py:6"
    assert found.control.stream == "[main/process@main.py:3#1] main"
    assert compare(run(None, "rng"), run(None, "rng")).first is None


@pytest.mark.parametrize("method", METHODS)
def test_multiprocessing_children_have_stable_names(run: Runner, method: str) -> None:
    result = run(POOL.replace("METHOD", method))
    assert text(result) == ""
    named = [name for name in result.children if name.startswith("main/process@main.py:9")]
    assert sorted(named) == ["main/process@main.py:9#0", "main/process@main.py:9#1"]
    for name in named:
        lines = {
            result.children[name].place(event)
            for stream in result.children[name].streams.values()
            for event in stream.events
        }
        assert "main.py:4" in lines
    assert compare(result, run()).first is None


def test_parent_comes_before_a_child_that_it_starts_later(run: Runner, project) -> None:  # type: ignore[no-untyped-def]
    project(
        main="""
            import random, subprocess, sys
            def choose(): return random.randrange(10**9)
            number = choose()
            subprocess.run([sys.executable, "worker.py", str(number)], check=True)
        """,
        worker="import sys\nfor _ in range(int(sys.argv[1]) % 997):\n    pass\n",
    )
    found = compare(run(), run())
    assert found.value is not None and found.value.where == "main.py:3"
    assert found.value.stream == "main"
    assert found.control is not None and found.control.where == "worker.py:2"


def test_children_behind_a_shell_and_without_python(run: Runner, project) -> None:  # type: ignore[no-untyped-def]
    project(
        main="""
            import os, subprocess, sys
            os.system(f'"{sys.executable}" worker.py' if os.name != "nt" else "python worker.py")
            subprocess.run("echo hi", shell=True, check=True)
            env = {k: v for k, v in os.environ.items() if not k.startswith(("WHY", "PYTHONPATH"))}
            subprocess.run([sys.executable, "worker.py"], env=env, check=True)
        """,
        worker="print('worked')\n",
    )
    result = run()
    assert result.exit_code == 0, result.stderr.decode()
    assert result.stdout.count(b"worked") == 2
    assert compare(result, run()).first is None


def test_children_get_their_own_controlled_random_numbers(run: Runner, project) -> None:  # type: ignore[no-untyped-def]
    project(
        main="""
            import subprocess, sys
            for _ in range(2): subprocess.run([sys.executable, "worker.py"], check=True)
        """,
        worker="import os, random\nprint(random.random(), os.urandom(4).hex())\n",
    )
    first, second = (text(run(None, "rng", "entropy")).split("\n") for _ in range(2))
    assert first == second
    assert first[0] != first[1]


@pytest.mark.skipif(sys.platform == "win32", reason="needs os.fork")
def test_fork_gives_each_process_its_own_log(run: Runner) -> None:
    source = """
        import os, random, sys
        random.seed(3)
        def branch(pid):
            if pid == 0:
                print("child", random.random() < 2, flush=True)
                sys.exit(0)
            os.waitpid(pid, 0)
            print("parent")
        branch(os.fork())
    """
    result = run(source)
    assert text(result) == "child True\nparent"
    assert result.trace is not None and result.trace.finished
    (child,) = result.children.values()
    assert child.finished and child.process == "main/process@main.py:10#0"
    assert ("rng", "random.random", "main.py:6") in child.counts
    controlled = [run(None, "rng") for _ in range(2)]
    assert compare(*controlled).control is None  # process ids still differ as values


@pytest.mark.skipif(sys.platform == "win32", reason="needs preexec_fn")
def test_code_between_fork_and_exec_does_not_start_a_log(run: Runner) -> None:
    source = """
        import subprocess
        def prepare(): return 1
        subprocess.run(["true"], preexec_fn=prepare, check=True)
    """
    result = run(source)
    assert text(result) == ""
    assert result.children == {}
