"""The controls that can be switched on for a run."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Control:
    """One group of sources that is controlled together."""

    name: str
    effect: str
    per_site: bool
    """Can it be applied to single call sites? If not, it covers the whole process."""


ALL: tuple[Control, ...] = (
    Control("clock", "time and datetime reads advance by fixed steps", True),
    Control("rng", "unseeded random generators get a fixed seed", True),
    Control("entropy", "os.urandom, secrets and uuid return repeatable bytes", True),
    Control("hashseed", "PYTHONHASHSEED=0", False),
    Control("dirorder", "directory listings are sorted", True),
    Control("threads", "one thread runs at a time, switching only when it blocks", False),
    Control("identity", "id() returns sequence numbers; on Linux ASLR is also off", True),
)
BY_NAME = {control.name: control for control in ALL}
NAMES: tuple[str, ...] = tuple(BY_NAME)


def parse(text: str) -> tuple[str, ...]:
    """Parse ``"clock,rng"``, ``"all"`` or ``"none"`` into control names."""
    if text in ("", "none"):
        return ()
    if text == "all":
        return NAMES
    names = [part.strip() for part in text.split(",") if part.strip()]
    unknown = [name for name in names if name not in BY_NAME]
    if unknown:
        raise ValueError(f"unknown control {unknown[0]!r}, expected one of: {', '.join(NAMES)}")
    return tuple(name for name in NAMES if name in names)
