"""Control: rng, for ``numpy.random``.

NumPy draws in C code. Patched are the functions of the module, the shared
``RandomState`` behind them, and the one place where every generator without a
seed gets its entropy. Compiled code that takes the shared state by itself also
gets the controlled one, but cannot be observed.
"""

from __future__ import annotations

import _random
import zlib

from whydiverge_rt import TYPE_CHECKING, originals
from whydiverge_rt.control_random import Draws
from whydiverge_rt.values import summarise

if TYPE_CHECKING:
    from typing import Any

    from whydiverge_rt.imports import PostImport
    from whydiverge_rt.sources import Sources

_RNG = "rng"
_WORDS = 8
_SEED_BITS = 128  # what ``SeedSequence`` reads by default


def _natural_bits(count: int) -> int:
    size = (count + 7) // 8
    return int.from_bytes(originals.urandom(size)) >> (size * 8 - count)


def _show(value: Any) -> str:
    """Contents of NumPy's own types. Anything else is shown as usual."""
    kind = type(value)
    if kind.__module__ != "numpy":
        return summarise(value)
    if kind.__name__ == "ndarray":
        if value.dtype.hasobject:
            return summarise(value)
        return f"array{value.shape} crc {zlib.crc32(value.tobytes()):08x}"
    return summarise(value.item())


class NumpyControl:
    """Patches NumPy in two steps, because its import creates a generator."""

    def __init__(self, sources: Sources) -> None:
        self._sources = sources
        self._loaded = False
        self._created: dict[str, int] = {}
        self._draws: Draws | None = None

    def install(self, hooks: PostImport) -> None:
        """Wait for the import."""
        hooks.when_imported("numpy.random.bit_generator", self._patch_seeds)
        hooks.when_imported("numpy.random", self._patch_module)

    def reseed(self, process: str) -> None:
        """Give this process its own controlled sequence."""
        if self._draws is not None and not self._draws.seeded:
            self._draws.controlled.seed(zlib.crc32(process.encode()))

    def _legacy_generator(self, plain: Any, sequence: Any) -> type:
        """Bit generator that ``RandomState`` creates before it looks at its seed.

        NumPy reads entropy even when a seed is given, and then throws it away. So
        the read is made up for when the generator is first used without a seed.
        """
        observed = self._observed

        class _Meta(type):
            """NumPy checks its generators against this class, and most are plain ones."""

            def __instancecheck__(cls, instance: object) -> bool:
                return isinstance(instance, plain)

        class MT19937(plain, metaclass=_Meta):  # type: ignore[misc]
            def __init__(self) -> None:
                super().__init__(sequence(_natural_bits(_SEED_BITS)))
                self._undecided = True

            def _legacy_seeding(self, seed: Any) -> None:
                self._undecided = False
                super()._legacy_seeding(seed)

            @property
            def capsule(self) -> Any:
                if self._undecided:
                    self._undecided = False
                    super().__init__(sequence(observed(_SEED_BITS)))
                return super().capsule

            def __reduce__(self) -> Any:
                create, (_, *arguments), *rest = super().__reduce__()
                return (create, (plain, *arguments), *rest)

        MT19937.__module__, MT19937.__qualname__ = plain.__module__, plain.__qualname__
        return MT19937

    def _patch_seeds(self, module: Any) -> None:
        def repeatable(count: int) -> int:
            site, via = self._sources.site()
            key = site or via
            number = self._created[key] = self._created.get(key, 0) + 1
            seed = int.from_bytes(f"numpy:{key}:{number}".encode())
            return _random.Random(seed).getrandbits(count)

        observed = self._observed = self._sources.wrap(
            _RNG, "numpy.random.SeedSequence()", _natural_bits, repeatable
        )

        def randbits(count: int) -> int:
            """The generator that the import creates matters only once it is used."""
            bits: int = observed(count) if self._loaded else _natural_bits(count)
            return bits

        module.randbits = randbits

    def _patch_module(self, module: Any) -> None:
        core = module.mtrand
        natural, state = core._rand, core.RandomState
        draws = self._draws = Draws(self._sources, "numpy.random", natural, state(0), _show)

        class RandomState(state):  # type: ignore[misc,valid-type]
            """Its methods are replaced on the instance, so it is still a real state."""

        controlled = self._sources.controlled(_RNG, "")
        shared = RandomState((draws.controlled if controlled else natural)._bit_generator)
        RandomState.__module__, RandomState.__qualname__ = state.__module__, state.__qualname__
        patched: dict[str, Any] = {
            name: draws.function(name)
            for name, value in vars(module).items()
            if getattr(value, "__self__", None) is natural
        }
        set_bit_generator = core.set_bit_generator

        def seed(seed: Any = None) -> None:
            draws.seeded = seed is not None
            fresh = [_natural_bits(32) for _ in range(_WORDS)]
            draws.natural.seed(fresh if seed is None else seed)
            draws.controlled.seed(0 if seed is None else seed)

        def use(bit_generator: Any) -> None:
            set_bit_generator(bit_generator)
            draws.natural = draws.controlled = state(bit_generator)
            draws.seeded = True

        def set_state(value: Any) -> None:
            draws.natural.set_state(value)
            draws.controlled.set_state(value)
            draws.seeded = True

        def get_state(*args: Any, **kwargs: Any) -> Any:
            return draws.current().get_state(*args, **kwargs)

        patched |= {"seed": seed, "set_state": set_state, "get_state": get_state}
        for name, function in patched.items():
            setattr(module, name, function)
            setattr(core, name, function)
            setattr(shared, name, function)
        module.set_bit_generator = core.set_bit_generator = use
        core._rand = shared
        core._MT19937 = self._legacy_generator(core._MT19937, module.SeedSequence)
        if hasattr(module, "_rand"):
            module._rand = shared
        self._loaded = True
