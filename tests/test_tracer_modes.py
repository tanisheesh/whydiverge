"""The fast tracer must see exactly what the tracer of values sees."""

import gzip
import json
from pathlib import Path

import pytest

from tests.conftest import Runner, text
from whydiverge.runner import RunResult
from whydiverge.trace import CODE_SHIFT, STREAM_SHIFT, CodeTable, load

EVERYTHING = """
    import asyncio, contextlib, functools, json, threading
    def numbers(n):
        for i in range(n):
            try:
                yield i
            except ValueError:
                yield -1
    def fails(depth):
        if depth == 0:
            raise KeyError(depth)
        fails(depth - 1)
    @contextlib.contextmanager
    def manager():
        yield 5
    def callbacks():
        ordered = sorted([3, 1, 2], key=lambda x: -x)
        text = json.dumps({"a": Odd()}, default=lambda x: str(type(x).__name__))
        return ordered, text, functools.reduce(lambda a, b: a + b, ordered)
    class Odd:
        def __init__(self):
            self.x = [y for y in range(3) if y]
    def flow():
        generator = numbers(4)
        next(generator)
        generator.throw(ValueError)
        list(generator)
        for depth in (0, 3):
            try:
                fails(depth)
            except KeyError:
                pass
        with manager() as five:
            total = five
        exec("total = 1")
        unfinished = numbers(9)
        next(unfinished)
        del unfinished
        return total
    print(flow(), callbacks())
"""
THREADS = """
    def work(n):
        for i in range(n):
            flow()
    before = [flow() for _ in range(3)]
    threads = [threading.Thread(target=work, args=(n,)) for n in (1, 2)]
    for thread in threads:
        thread.start()
        thread.join()
    after = flow()
    async def task(n):
        for _ in range(n):
            await asyncio.sleep(0)
        return n
    async def main():
        return await asyncio.gather(task(1), task(3))
    print(asyncio.run(main()))
    print(flow())
"""


def _events(result: RunResult) -> dict[str, list[str]]:
    trace = result.trace
    assert trace is not None
    return {
        name: [trace.describe(event) for event in stream.events]
        for name, stream in trace.streams.items()
    }


@pytest.mark.parametrize("source", [EVERYTHING, EVERYTHING + THREADS])
def test_both_tracers_record_the_same_events(run: Runner, source: str) -> None:
    fast, slow = run(source, trace="control"), run(None, trace="values")
    assert text(fast) == text(slow)
    assert _events(fast) == _events(slow)
    assert sum(map(len, _events(fast).values())) > 100


@pytest.mark.parametrize("mode", ["control", "values"])
def test_tracing_does_not_keep_objects_alive(run: Runner, mode: str) -> None:
    """Reading the variables of a frame leaves a copy behind in Python 3.12."""
    source = """
        class Loud:
            def __del__(self):
                print("freed")
        def work():
            thing = Loud()
            print("made")
            del thing
            print("after")
        def snapshot():
            thing = Loud()
            kept = locals()
            print("made")
            print("thing" in kept)
            return kept
        work()
        assert "thing" in snapshot()
    """
    result = run(source, trace=mode)
    assert text(result).split() == ["made", "freed", "after", "made", "True", "freed"]


def test_short_events_survive_chunks_and_source_reads(run: Runner) -> None:
    """Longer than one chunk, with reads between the lines of one function."""
    source = """
        import time
        def loop(n):
            total = 0
            for i in range(n):
                total += i
                if i % 1000 == 0:
                    time.time()
            return total
        loop(20000)
        loop(3)
    """
    fast, slow = run(source, trace="control"), run(None, trace="values")
    assert _events(fast) == _events(slow)
    assert fast.trace is not None and slow.trace is not None
    positions = [
        [read.position for read in trace.streams["main"].reads]
        for trace in (fast.trace, slow.trace)
    ]
    assert positions[0] == positions[1]
    assert len(positions[0]) == 21


@pytest.mark.parametrize("mode", ["control", "values"])
def test_detail_limit_gives_the_same_hashes_in_every_run(run: Runner, mode: str) -> None:
    source = """
        def loop(n):
            for i in range(n):
                i += 1
        loop(30000)
        for _ in range(2000):
            loop(2)
    """
    runs = [run(source, trace=mode, max_events=20000) for _ in range(2)]
    hashes = [result.trace.streams["main"].checkpoints for result in runs if result.trace]
    assert hashes[0] == hashes[1]
    assert len(hashes[0]) > 5
    other = run(source.replace("range(2000)", "range(2001)"), trace=mode, max_events=20000)
    assert other.trace is not None
    assert other.trace.streams["main"].checkpoints != hashes[0]


def test_recordings_of_version_1_can_still_be_read(tmp_path: Path) -> None:
    """There, code number 0 was a normal one and every event was complete."""
    records = [
        {"t": "head", "version": 1},
        {"t": "stream", "s": [0, "main"]},
        {"t": "stream", "s": [1, "main/thread@a.py:1#0"]},
        {"t": "code", "c": [0, "a.py", "f", 1]},
        {"t": "code", "c": [1, "b.py", "g", 5]},
        {"t": "ev", "e": [1 << CODE_SHIFT | 6, 2, 1 << STREAM_SHIFT | 3, 4]},
        {"t": "end", "open": [], "counts": []},
    ]
    path = tmp_path / "trace-0.jsonl.gz"
    path.write_bytes(gzip.compress("".join(json.dumps(r) + "\n" for r in records).encode()))
    trace = load(path, CodeTable())
    places = [trace.place(event) for event in trace.streams["main"].events]
    assert places == ["b.py:6", "a.py:2", "a.py:4"]
    assert trace.process == "main"
