"""NumPy is not a dependency of the tool, so these tests need the ``dev`` group."""

from tests.conftest import Runner, text
from whydiverge.runner import RunResult

SHARED = """
    import numpy as np
    from numpy.random import mtrand
    def shared():
        return np.random.rand(), np.random.randint(10**9), int(np.random.normal(size=5).sum() * 1e6)
    def direct():
        return mtrand._rand.uniform(), np.random.random_sample(), np.random.ranf()
    def own():
        return np.random.default_rng().random(), np.random.RandomState().rand()
    def scrambled():
        numbers = np.arange(50)
        np.random.shuffle(numbers)
        return numbers.tolist()
    print(shared(), direct(), own(), scrambled())
"""


def _reads(result: RunResult) -> set[tuple[str, str, str]]:
    assert result.trace is not None
    return {key for key in result.trace.counts if key[0] in ("rng", "entropy")}


def test_numpy_is_controlled_and_named_at_the_line_that_draws(run: Runner) -> None:
    free = [run(SHARED) for _ in range(2)]
    assert text(free[0]) != text(free[1])
    assert ("rng", "numpy.random.rand", "main.py:5") in _reads(free[0])
    assert ("rng", "numpy.random.uniform", "main.py:7") in _reads(free[0])
    assert ("rng", "numpy.random.SeedSequence()", "main.py:9") in _reads(free[0])
    assert not [key for key in _reads(free[0]) if key[0] == "entropy"]
    assert text(run(None, "rng")) == text(run(None, "rng"))


def test_entropy_control_alone_leaves_numpy_random(run: Runner) -> None:
    assert text(run(SHARED, "entropy")) != text(run(None, "entropy"))


def test_seeded_numpy_gives_its_documented_numbers(run: Runner) -> None:
    source = """
        import numpy as np
        np.random.seed(5)
        first = np.random.rand(3).tolist()
        state = np.random.get_state()
        ahead = np.random.randint(1000)
        np.random.set_state(state)
        same = np.random.RandomState(5).rand(3).tolist()
        print(first == same, ahead == np.random.randint(1000), np.random.default_rng(5).random())
        np.random.set_bit_generator(np.random.PCG64(7))
        print(np.random.rand() == np.random.Generator(np.random.PCG64(7)).random())
        print(isinstance(np.random.mtrand._rand, np.random.RandomState))
    """
    plain = text(run(source, trace="off"))
    assert plain.split("\n")[0].startswith("True True ")
    assert plain.endswith("True\nTrue")
    for controls in ((), ("rng",)):
        result = run(None, *controls)
        assert text(result) == plain
        assert not _reads(result)


def test_seeding_with_nothing_is_a_source_again(run: Runner) -> None:
    source = """
        import numpy as np
        np.random.seed(5)
        np.random.seed()
        print(np.random.rand())
    """
    assert text(run(source)) != text(run(None))
    assert text(run(None, "rng")) == text(run(None, "rng"))


def test_copies_of_numpy_states_are_ordinary_objects(run: Runner) -> None:
    source = """
        import copy, pickle
        import numpy as np
        for state in (np.random.RandomState(3), np.random.mtrand._rand, np.random.RandomState()):
            twin = pickle.loads(pickle.dumps(state))
            print(twin.rand() == copy.deepcopy(state).rand(), type(twin) is np.random.RandomState)
        print(np.random.RandomState()._bit_generator.state["bit_generator"])
    """
    assert set(text(run(source, "rng")).split("\n")) == {"True True", "MT19937"}


def test_numpy_control_can_be_limited_to_a_line(run: Runner) -> None:
    source = """
        import numpy as np
        print(np.random.rand())
        print(np.random.rand())
    """
    limited = {"rng": ("main.py:3",)}
    first, second = (text(run(source, "rng", sites=limited)).split("\n") for _ in range(2))
    assert first[0] == second[0]
    assert first[1] != second[1]
