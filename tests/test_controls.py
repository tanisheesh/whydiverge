"""Each control makes its source repeatable, and only its source."""

import sys

import pytest

from tests.conftest import Runner, text
from whydiverge import controls

# ruff: noqa: E501
SAMPLES = {
    "clock": "import time, datetime\nprint(time.time_ns(), datetime.datetime.now(), time.perf_counter())",
    "rng": "import random\nprint(random.random(), random.Random().random(), random.choice(range(10**9)))",
    "entropy": "import os, uuid, secrets\nprint(os.urandom(8), uuid.uuid4(), uuid.uuid1(), secrets.token_hex())",
    "hashseed": "print(hash('abc'), list({'a', 'b', 'c', 'd', 'e'}))",
    "identity": "xs = [object() for _ in range(3)]\nprint([id(x) for x in xs])",
}
RACE = """\
import threading, time
out = []
def job(n):
    for _ in range(3):
        time.sleep(0.001)
        out.append(n)
ts = [threading.Thread(target=job, args=(n,)) for n in range(6)]
for t in ts: t.start()
for t in ts: t.join()
print(out)
"""


@pytest.mark.parametrize("name", SAMPLES)
def test_control_repeats_its_source(run: Runner, name: str) -> None:
    assert text(run(SAMPLES[name])) != text(run(None))
    assert text(run(None, name)) == text(run(None, name))


def test_directory_order_is_permuted_unless_controlled(run: Runner) -> None:
    source = """\
    import os
    os.makedirs("d", exist_ok=True)
    for n in range(8): open(f"d/{n}", "w").close()
    print(os.listdir("d"), [e.name for e in os.scandir("d")])
    """
    assert len({text(run(source)) for _ in range(4)}) > 1
    names = [str(n) for n in range(8)]
    assert text(run(None, "dirorder")) == f"{names} {names}"
    assert text(run(None, perturb=False)) == text(run(None, perturb=False))


def test_serialised_threads_repeat(run: Runner) -> None:
    assert len({text(run(RACE, "threads", "clock")) for _ in range(5)}) == 1


def test_seeded_generators_are_left_alone(run: Runner) -> None:
    source = "import random\nrandom.seed(5)\nprint(random.random(), random.Random(3).random())"
    assert text(run(source, *controls.NAMES)) == text(run(source, trace="none"))


HIDDEN = "import random\ng = random._inst\nprint(g.choice(range(10**9)), g.random(), g.sample(range(10**6), 3))"


def test_shared_generator_used_directly_is_controlled(run: Runner) -> None:
    """NetworkX draws from ``random._inst`` instead of calling ``random.choice``."""
    assert text(run(HIDDEN)) != text(run(None))
    controlled = run(None, "rng")
    assert text(controlled) == text(run(None, "rng"))
    assert controlled.trace is not None
    assert ("rng", "random.choice", "main.py:3") in controlled.trace.counts


def test_shared_generator_keeps_its_type_and_seed(run: Runner) -> None:
    source = """\
    import copy, random
    g = random._inst
    print(type(g) is random.Random, isinstance(g, random.Random))
    g.seed(5)
    print(g.random(), random.random(), g.getrandbits(40))
    state = g.getstate()
    twin = copy.deepcopy(g)
    print(g.random() == twin.random())
    g.setstate(state)
    print(g.gauss(0, 1), random.choice("abcdef"))
    """
    expected = text(run(source, trace="none"))
    assert text(run(None)) == expected
    assert text(run(None, *controls.NAMES)) == expected


def test_control_can_be_limited_to_a_call_site(run: Runner, project: object, tmp_path) -> None:  # type: ignore[no-untyped-def]
    from whydiverge.runner import RunSpec, execute

    (tmp_path / "project").mkdir()
    (tmp_path / "project" / "main.py").write_text(
        "import random\nprint(random.random())\nprint(random.random())\n"
    )
    spec = RunSpec((sys.executable, "main.py"), tmp_path / "project")
    spec = spec.with_controls(("rng",), {"rng": ("main.py:3",)})
    outputs = [execute(spec, tmp_path / f"r{n}").stdout.split() for n in range(2)]
    assert outputs[0][0] != outputs[1][0]
    assert outputs[0][1] == outputs[1][1]


def test_sleep_moves_the_virtual_clock_by_its_exact_length(run: Runner) -> None:
    """The sleep itself stays real, since other threads may be doing real work meanwhile."""
    source = """\
    import time
    start = time.monotonic()
    time.sleep(0.25)
    print(round(time.monotonic() - start, 6))
    """
    assert text(run(source, "clock")) == text(run(source, "clock")) == "0.25001"


def test_real_deadlock_is_found_quickly(run: Runner) -> None:
    source = """\
    import threading
    a, b = threading.Lock(), threading.Lock()
    gate = threading.Barrier(2)
    def job(x, y):
        with x:
            gate.wait()
            with y: pass
    ts = [threading.Thread(target=job, args=p) for p in ((a, b), (b, a))]
    for t in ts: t.start()
    for t in ts: t.join()
    """
    result = run(source, "threads")
    assert result.hung
    assert result.seconds < 15


@pytest.mark.parametrize("chosen", [(), ("threads",), controls.NAMES])
def test_standard_library_still_works(run: Runner, chosen: tuple[str, ...]) -> None:
    source = """\
    import asyncio, queue, socket, threading, datetime, pickle, random, tempfile
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as pool:
        print(sorted(pool.map(lambda n: n * n, range(5))))
    q = queue.Queue(1)
    threading.Thread(target=lambda: [q.put(n) for n in range(3)]).start()
    print([q.get(timeout=5) for _ in range(3)])
    try:
        q.get(timeout=0.01)
    except queue.Empty:
        print("empty")
    c = threading.Condition(); done = []
    def waiter():
        with c:
            c.wait_for(lambda: done, 5); print("woken")
    t = threading.Thread(target=waiter); t.start()
    with c:
        done.append(1); c.notify_all()
    t.join()
    timer = threading.Timer(0.01, lambda: print("timer")); timer.start(); timer.join()
    async def serve():
        async def echo(r, w):
            w.write(await r.readline()); await w.drain(); w.close()
        server = await asyncio.start_server(echo, "127.0.0.1", 0)
        r, w = await asyncio.open_connection(*server.sockets[0].getsockname())
        w.write(b"hi\\n"); print(await r.readline()); w.close(); server.close()
        try:
            await asyncio.wait_for(asyncio.sleep(50), 0.01)
        except TimeoutError:
            print("timeout")
        print(await asyncio.to_thread(lambda: 7))
    asyncio.run(serve())
    a, b = socket.socketpair()
    threading.Thread(target=lambda: a.sendall(b"x")).start()
    print(b.recv(1)); a.close(); b.close()
    now = datetime.datetime.now()
    print(pickle.loads(pickle.dumps(now)) == now, isinstance(now, datetime.datetime))
    print(type(now + datetime.timedelta(1)).__name__, datetime.date.today() <= now.date())
    with tempfile.TemporaryDirectory() as d: print(bool(d))
    """
    expected = [
        "[0, 1, 4, 9, 16]", "[0, 1, 2]", "empty", "woken", "timer", "b'hi\\n'", "timeout", "7",
        "b'x'", "True True", "datetime True", "True",
    ]  # fmt: skip
    assert text(run(source, *chosen)).split("\n") == expected


def test_unknown_control_is_an_error() -> None:
    with pytest.raises(ValueError, match="gravity"):
        controls.parse("clock,gravity")


def test_control_lists() -> None:
    assert controls.parse("all") == controls.NAMES
    assert controls.parse("none") == ()
    assert controls.parse("rng, clock") == ("clock", "rng")
