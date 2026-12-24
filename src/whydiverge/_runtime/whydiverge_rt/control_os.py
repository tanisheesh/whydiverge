"""Controls: dirorder (directory listings) and identity (``id()``)."""

from __future__ import annotations

import _random
import builtins
import os

from whydiverge_rt import originals
from whydiverge_rt.imports import BuiltinLike, replace_everywhere
from whydiverge_rt.sources import Sources
from whydiverge_rt.values import summarise

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from types import TracebackType
    from typing import Any


def _shuffled(items: list[Any], generator: _random.Random) -> list[Any]:
    keyed = sorted((generator.random(), index) for index in range(len(items)))
    return [items[index] for _, index in keyed]


class _Entries:
    """Stands in for the iterator that ``os.scandir`` returns."""

    def __init__(self, entries: list[Any]) -> None:
        self._iterator: Iterator[Any] = iter(entries)
        self.names = [entry.name for entry in entries]

    def __iter__(self) -> _Entries:
        return self

    def __next__(self) -> Any:
        return next(self._iterator)

    def close(self) -> None:
        self._iterator = iter(())

    def __enter__(self) -> _Entries:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.close()


def install_dirorder(sources: Sources, *, perturb: bool) -> None:
    """Sort listings when controlled. Otherwise permute them if asked to.

    The order is documented as arbitrary, but it rarely changes between two
    runs on one machine, so an unperturbed run would hide the dependency.
    """
    generator = _random.Random(int.from_bytes(originals.urandom(8)))

    def listed(path: Any) -> list[Any]:
        return originals.listdir(path)

    def scanned(path: Any) -> list[Any]:
        with originals.scandir(path) as entries:
            return list(entries)

    def install(name: str, read: Callable[[Any], list[Any]], key: Any, finish: Any) -> None:
        def natural(path: Any = ".") -> Any:
            items = read(path)
            return finish(_shuffled(items, generator) if perturb else items)

        def controlled(path: Any = ".") -> Any:
            return finish(sorted(read(path), key=key))

        original = getattr(os, name)

        def show(value: Any) -> str:
            return summarise(value if name == "listdir" else value.names)

        wrapped = sources.wrap("dirorder", f"os.{name}", natural, controlled, show)
        observed = BuiltinLike(name, wrapped)
        setattr(os, name, observed)
        replace_everywhere(original, observed)

    install("listdir", listed, None, list)
    install("scandir", scanned, lambda entry: entry.name, _Entries)


def install_identity(sources: Sources) -> None:
    """Number addresses in the order they are first asked for.

    Two live objects never share an address, so the numbers keep the only
    guarantee that ``id()`` gives.
    """
    numbers: dict[int, int] = {}

    def fake(value: object) -> int:
        address = originals.real_id(value)
        return numbers.setdefault(address, 0x10000 + 16 * len(numbers))

    observed: Any = BuiltinLike("id", sources.wrap("identity", "id", originals.real_id, fake))
    builtins.id = observed
