"""Control: clock, for programs that read it through ``ctypes``.

Only well-known functions of the system libraries are covered. The function
itself stays as it is. A check that ``ctypes`` calls after it replaces the
result, or the number that it wrote to memory.
"""

from __future__ import annotations

from whydiverge_rt import TYPE_CHECKING
from whydiverge_rt.vclock import MONOTONIC_EPOCH, WALL_EPOCH, VirtualClock

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

    from whydiverge_rt.imports import PostImport
    from whydiverge_rt.sources import Sources

    Check = Callable[[Any, Any, Any], Any]

_SYSTEM = ("kernel32", "kernelbase", "winmm", "ntdll", "msvcrt", "ucrtbase", "libc.", "librt.")
_FILETIME_OFFSET = 116_444_736_000_000_000  # from 1601 to 1970, in units of 100 ns
_COARSE_OR_REAL = (0, 5)  # CLOCK_REALTIME and CLOCK_REALTIME_COARSE


def _is_system(library: Any) -> bool:
    if library is None:  # the running program, which contains the C library
        return True
    name = library.replace("\\", "/").rsplit("/", 1)[-1].lower() if type(library) is str else ""
    return name.startswith(_SYSTEM)


class CtypesClock:
    """Builds one check per function."""

    def __init__(self, sources: Sources, clock: VirtualClock) -> None:
        self._sources = sources
        self._clock = clock

    def install(self, hooks: PostImport) -> None:
        """Wait for ``ctypes``."""
        hooks.when_imported("ctypes", self._patch)

    def _patch(self, module: Any) -> None:
        self._ctypes = module
        self._find = module.CDLL.__getitem__
        checks = self._returned() | self._written()

        def getitem(library: Any, key: Any) -> Any:
            function = self._find(library, key)
            if type(key) is str and key in checks and _is_system(library._name):
                function.errcheck = checks[key]
            return function

        module.CDLL.__getitem__ = getitem

    def _wall(self) -> float:
        return WALL_EPOCH + self._clock.read()

    def _monotonic(self) -> float:
        return MONOTONIC_EPOCH + self._clock.read()

    def _returned(self) -> dict[str, Check]:
        """Functions that return the time."""

        def check(name: str) -> Check:
            observed = self._sources.wrap(
                "clock",
                f"ctypes {name}",
                lambda ticks: ticks,
                lambda _: int(self._monotonic() * 1000),
            )
            return lambda result, _function, _args: (
                observed(result) if type(result) is int else result
            )

        return {name: check(name) for name in ("GetTickCount", "GetTickCount64", "timeGetTime")}

    def _written(self) -> dict[str, Check]:
        """Functions that write the time to a place that the caller names."""

        def counter(_args: Any) -> list[int]:
            return [int(self._monotonic() * self._counter_frequency())]

        def filetime(_args: Any) -> list[int]:
            return [int(self._wall() * 10_000_000) + _FILETIME_OFFSET]

        def timespec(args: Any) -> list[int]:
            which = getattr(args[0], "value", args[0])
            now = self._wall() if which in _COARSE_OR_REAL else self._monotonic()
            return [int(now), int(now % 1 * 1_000_000_000)]

        def timeval(_args: Any) -> list[int]:
            now = self._wall()
            return [int(now), int(now % 1 * 1_000_000)]

        int64, long = self._ctypes.c_int64, self._ctypes.c_long
        return {
            "QueryPerformanceCounter": self._writes("QueryPerformanceCounter", 0, int64, counter),
            "GetSystemTimeAsFileTime": self._writes("GetSystemTimeAsFileTime", 0, int64, filetime),
            "GetSystemTimePreciseAsFileTime": self._writes(
                "GetSystemTimePreciseAsFileTime", 0, int64, filetime
            ),
            "clock_gettime": self._writes("clock_gettime", 1, long * 2, timespec),
            "gettimeofday": self._writes("gettimeofday", 0, long * 2, timeval),
        }

    def _writes(
        self, name: str, position: int, kind: Any, fake: Callable[[Any], list[int]]
    ) -> Check:
        """``kind`` is the layout of the memory that the function fills."""

        def real(_args: Any, memory: Any) -> Any:
            return self._read(memory)

        def replace(args: Any, memory: Any) -> Any:
            values = fake(args)
            if hasattr(memory, "value"):
                memory.value = values[0]
            else:
                memory[:] = values
            return self._read(memory)

        observed = self._sources.wrap("clock", f"ctypes {name}", real, replace)

        def check(result: Any, _function: Any, args: Any) -> Any:
            address = self._address(args[position]) if len(args) > position else None
            if address:
                observed(args, kind.from_address(address))
            return result

        return check

    @staticmethod
    def _read(memory: Any) -> Any:
        return memory.value if hasattr(memory, "value") else list(memory)

    def _address(self, argument: Any) -> int | None:
        ctypes = self._ctypes
        if argument is None or type(argument) is int:
            return argument
        if type(argument).__name__ == "CArgObject":  # what ``byref`` returns
            argument = argument._obj
        if isinstance(argument, (ctypes._Pointer, ctypes.c_void_p)):
            address: int | None = ctypes.cast(argument, ctypes.c_void_p).value
            return address
        return int(ctypes.addressof(argument))

    def _counter_frequency(self) -> int:
        frequency = self._ctypes.c_int64()
        library = self._ctypes.windll.kernel32
        self._find(library, "QueryPerformanceFrequency")(self._ctypes.byref(frequency))
        return int(frequency.value)
