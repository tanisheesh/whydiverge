"""Controls: rng (``random``) and entropy (``os.urandom``, ``secrets``, ``uuid``)."""

from __future__ import annotations

import _random
import os
import zlib

from whydiverge_rt import TYPE_CHECKING, originals
from whydiverge_rt.imports import BuiltinLike, PostImport, replace_everywhere
from whydiverge_rt.sources import Sources
from whydiverge_rt.streams import Streams
from whydiverge_rt.values import summarise

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

_STATE_METHODS = {"seed", "getstate", "setstate"}


class EntropyPool:
    """Repeatable bytes, one sequence per thread, different in each process."""

    def __init__(self, streams: Streams) -> None:
        self._streams = streams
        self._process = "0"
        self._generators: dict[int, _random.Random] = {}

    def reseed(self, process: str) -> None:
        """Give this process its own sequences."""
        self._process = process
        self._generators.clear()

    def take(self, count: int) -> bytes:
        """Return ``count`` bytes."""
        base = self._streams.local.base
        generator = self._generators.get(base)
        if generator is None:
            name = self._streams.names[base] if base >= 0 else "?"
            seed = int.from_bytes(f"{self._process}:{name}".encode())
            generator = self._generators[base] = _random.Random(seed)
        return generator.getrandbits(count * 8).to_bytes(count) if count else b""


def install_entropy(sources: Sources, pool: EntropyPool, hooks: PostImport) -> None:
    """Patch the operating system entropy calls."""
    wrapped = sources.wrap("entropy", "os.urandom", originals.urandom, pool.take)
    observed: Any = BuiltinLike("urandom", wrapped)
    os.urandom = observed
    replace_everywhere(originals.urandom, observed)
    if hasattr(os, "getrandom"):
        real = os.getrandom
        fake = lambda size, flags=0: pool.take(size)  # noqa: E731
        wrapped = sources.wrap("entropy", "os.getrandom", real, fake)
        setattr(os, "getrandom", BuiltinLike("getrandom", wrapped))  # noqa: B010

    def patch_uuid(module: Any) -> None:
        real_uuid1 = module.uuid1

        def fake_uuid1(node: Any = None, clock_seq: Any = None) -> Any:
            return module.UUID(bytes=pool.take(16), version=1)

        module.uuid1 = sources.wrap("entropy", "uuid.uuid1", real_uuid1, fake_uuid1, str)

    hooks.when_imported("uuid", patch_uuid)


class Draws:
    """The two states behind the functions of a module that share one generator."""

    def __init__(
        self,
        sources: Sources,
        prefix: str,
        natural: Any,
        controlled: Any,
        show: Callable[[Any], str] = summarise,
    ) -> None:
        self.natural = natural
        self.controlled = controlled
        self.seeded = False
        """Explicitly seeded by the program: repeatable, so not a source."""
        self._sources = sources
        self._prefix = prefix
        self._show = show

    def current(self) -> Any:
        """The state that a program should see."""
        return self.controlled if self._sources.active("rng") else self.natural

    def function(self, name: str) -> BuiltinLike:
        """Stand-in for the module function ``name``."""

        def real(*args: Any, **kwargs: Any) -> Any:
            return getattr(self.natural, name)(*args, **kwargs)

        def fake(*args: Any, **kwargs: Any) -> Any:
            return getattr(self.controlled, name)(*args, **kwargs)

        observed = self._sources.wrap("rng", f"{self._prefix}.{name}", real, fake, self._show)

        def draw(*args: Any, **kwargs: Any) -> Any:
            if not self.seeded:
                return observed(*args, **kwargs)
            return getattr(self.current(), name)(*args, **kwargs)

        return BuiltinLike(name, draw)


class RandomControl:
    """Patches the ``random`` module."""

    def __init__(self, sources: Sources) -> None:
        self._sources = sources
        self._draws: Draws | None = None

    def install(self, hooks: PostImport) -> None:
        """Wait for the import."""
        hooks.when_imported("random", self._patch)

    def reseed(self, process: str) -> None:
        """Python reseeds the shared generator of a forked process, so do the same."""
        if self._draws is not None:
            self._draws.seeded = False
            self._draws.controlled.seed(f"whydiverge:{process}")

    def _patch(self, module: Any) -> None:
        sources, natural = self._sources, module._inst
        original_seed = module.Random.seed
        controlled = module.Random(0)
        draws = self._draws = Draws(sources, "random", natural, controlled)
        created: dict[str, int] = {}

        def seed(self: Any, a: Any = None, version: int = 2) -> None:
            """Observe generators that would seed themselves from the system."""
            if a is not None or self is natural or self is controlled:
                original_seed(self, a, version)
                return

            def repeatable() -> None:
                site, via = sources.site()
                key = site or via
                created[key] = created.get(key, 0) + 1
                original_seed(self, f"whydiverge:{key}:{created[key]}", 2)

            def show(_: Any) -> str:
                return f"state {zlib.crc32(repr(self.getstate()).encode()):08x}"

            sources.wrap("rng", "random.Random()", lambda: original_seed(self), repeatable, show)()

        module.Random.seed = seed

        def reseed(a: Any = None, version: int = 2) -> None:
            draws.seeded = a is not None
            original_seed(natural, a, version)
            original_seed(controlled, 0 if a is None else a, version)

        def setstate(state: Any) -> None:
            draws.seeded = True
            natural.setstate(state)
            controlled.setstate(state)

        module.seed, module.setstate = reseed, setstate
        module.getstate = lambda: draws.current().getstate()
        for name, value in list(vars(module).items()):
            if getattr(value, "__self__", None) is natural and name not in _STATE_METHODS:
                setattr(module, name, draws.function(name))
        module._inst = _shared_generator(module)


def _shared_generator(module: Any) -> Any:
    """Stand-in for ``random._inst``, which some libraries use directly.

    It is an ordinary ``Random``, but all its methods are the patched functions
    of the module, so both ways to draw share one state.
    """
    shared = module.Random(0)
    for name in dir(module.Random):
        if not name.startswith("_") and callable(getattr(module, name, None)):
            setattr(shared, name, getattr(module, name))
    return shared
