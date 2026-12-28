"""Control: clock. Covers ``time`` and ``datetime``."""

from __future__ import annotations

import time

from whydiverge_rt import TYPE_CHECKING, originals
from whydiverge_rt.imports import BuiltinLike, PostImport, replace_everywhere
from whydiverge_rt.sources import Sources
from whydiverge_rt.vclock import MONOTONIC_EPOCH, WALL_EPOCH, VirtualClock

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

    from whydiverge_rt.extensions import StandIns

_NAME = "clock"
_MONOTONIC = ("monotonic", "perf_counter", "process_time", "thread_time")
_FORMATTERS = {"gmtime": 0, "localtime": 0, "ctime": 0}


def _patch(module: Any, name: str, replacement: Any) -> None:
    original = getattr(module, name)
    if not isinstance(replacement, type):
        replacement = BuiltinLike(name, replacement)
    setattr(module, name, replacement)
    replace_everywhere(original, replacement)


def _seconds_and_ns(sources: Sources, clock: VirtualClock, name: str, epoch: float) -> None:
    def seconds() -> float:
        return epoch + clock.read()

    def nanoseconds() -> int:
        return int(epoch) * 1_000_000_000 + int(clock.read() * 1e9)

    for suffix, fake in (("", seconds), ("_ns", nanoseconds)):
        full = name + suffix
        real: Callable[..., Any] = getattr(time, full)
        _patch(time, full, sources.wrap(_NAME, f"time.{full}", real, fake))


def _patch_formatters(sources: Sources, clock: VirtualClock) -> None:
    """``time.localtime()`` and friends read the clock only without an argument."""

    def install(name: str, position: int) -> None:
        real = getattr(time, name)

        def fake(*args: Any) -> Any:
            return real(*args[:position], WALL_EPOCH + clock.read())

        observed = sources.wrap(_NAME, f"time.{name}", real, fake)

        def formatter(*args: Any) -> Any:
            explicit = len(args) > position and args[position] is not None
            return real(*args) if explicit else observed(*args[:position])

        _patch(time, name, formatter)

    for name, position in _FORMATTERS.items():
        install(name, position)

    localtime, strftime, asctime = time.localtime, time.strftime, time.asctime
    _patch(time, "strftime", lambda fmt, t=None: strftime(fmt, localtime() if t is None else t))
    _patch(time, "asctime", lambda t=None: asctime(localtime() if t is None else t))


def _patch_clock_gettime(sources: Sources, clock: VirtualClock) -> None:
    realtime = getattr(time, "CLOCK_REALTIME", None)
    if realtime is None:
        return

    def fake(clock_id: int) -> float:
        epoch = WALL_EPOCH if clock_id == realtime else MONOTONIC_EPOCH
        return epoch + clock.read()

    def fake_ns(clock_id: int) -> int:
        return int(fake(clock_id) * 1e9)

    for name, function in (("clock_gettime", fake), ("clock_gettime_ns", fake_ns)):
        real = getattr(time, name)
        _patch(time, name, sources.wrap(_NAME, f"time.{name}", real, function))


def _patch_datetime(
    sources: Sources, clock: VirtualClock, stand_ins: StandIns, module: Any
) -> None:
    real_datetime, real_date = module.datetime, module.date

    def moment(tz: Any = None) -> Any:
        return real_datetime.fromtimestamp(WALL_EPOCH + clock.read(), tz)

    read_now = sources.wrap(
        _NAME, "datetime.now", lambda tz=None: real_datetime.now(tz), moment, str
    )

    class _Meta(type):
        """Instances made by C code are plain ``datetime`` objects and must still match."""

        real: type

        def __instancecheck__(cls, instance: object) -> bool:
            return isinstance(instance, cls.real)

        def __subclasscheck__(cls, subclass: type) -> bool:
            return issubclass(subclass, cls.real)

    class datetime(real_datetime, metaclass=_Meta):  # type: ignore[misc,valid-type] # noqa: N801
        real = real_datetime

        @classmethod
        def now(cls, tz: Any = None) -> Any:
            return _convert(cls, read_now(tz))

        @classmethod
        def today(cls) -> Any:
            return _convert(cls, read_now(None))

        @classmethod
        def utcnow(cls) -> Any:
            return _convert(cls, read_now(module.timezone.utc).replace(tzinfo=None))

    class date(real_date, metaclass=_Meta):  # type: ignore[misc,valid-type] # noqa: N801
        real = real_date

        @classmethod
        def today(cls) -> Any:
            now = read_now(None)
            return cls(now.year, now.month, now.day)

    def _convert(cls: Any, value: Any) -> Any:
        return cls(
            value.year, value.month, value.day, value.hour, value.minute, value.second,
            value.microsecond, value.tzinfo, fold=value.fold,
        )  # fmt: skip

    for name, fake in (("datetime", datetime), ("date", date)):
        fake.__module__, fake.__qualname__ = "datetime", name
        stand_ins.add(module, name, fake.real, fake)
        _patch(module, name, fake)


def install(sources: Sources, clock: VirtualClock, hooks: PostImport) -> None:
    """Patch every clock read reachable from Python code."""
    _seconds_and_ns(sources, clock, "time", WALL_EPOCH)
    for name in _MONOTONIC:
        if hasattr(time, name):
            _seconds_and_ns(sources, clock, name, MONOTONIC_EPOCH)
    _patch_formatters(sources, clock)
    _patch_clock_gettime(sources, clock)
    hooks.when_imported(
        "datetime", lambda module: _patch_datetime(sources, clock, hooks.stand_ins, module)
    )


def patch_sleep(clock: VirtualClock) -> None:
    """Sleeping takes real time and also moves the controlled clock."""

    def sleep(seconds: float) -> None:
        originals.sleep(seconds)
        clock.advance(float(seconds))

    _patch(time, "sleep", sleep)
