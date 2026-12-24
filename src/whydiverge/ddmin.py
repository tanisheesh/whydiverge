"""Delta debugging (Zeller and Hildebrandt's ``ddmin``)."""

from collections.abc import Callable, Sequence


def ddmin[T](items: Sequence[T], accept: Callable[[tuple[T, ...]], bool]) -> tuple[T, ...]:
    """Return a subset that is still accepted, where no single item can be removed.

    ``accept(items)`` must be true for the full set. The caller has to check
    that. Results are cached, so ``accept`` sees each subset at most once.
    """
    cache: dict[tuple[T, ...], bool] = {}

    def check(subset: tuple[T, ...]) -> bool:
        if subset not in cache:
            cache[subset] = accept(subset)
        return cache[subset]

    current = tuple(items)
    if not current or check(()):
        return ()
    parts = 2
    while len(current) >= 2:
        chunks = _split(current, parts)
        reduced = next((chunk for chunk in chunks if len(chunks) > 1 and check(chunk)), None)
        if reduced is not None:
            current, parts = reduced, 2
            continue
        complements = [tuple(x for x in current if x not in chunk) for chunk in chunks]
        reduced = next((rest for rest in complements if check(rest)), None)
        if reduced is not None:
            current, parts = reduced, max(parts - 1, 2)
        elif parts >= len(current):
            break
        else:
            parts = min(len(current), parts * 2)
    return current


def _split[T](items: tuple[T, ...], parts: int) -> list[tuple[T, ...]]:
    size, extra = divmod(len(items), parts)
    chunks = []
    start = 0
    for index in range(parts):
        end = start + size + (1 if index < extra else 0)
        if end > start:
            chunks.append(items[start:end])
        start = end
    return chunks
