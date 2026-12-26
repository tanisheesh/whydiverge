"""Clocks that a program reads through ``ctypes``."""

import sys

import pytest

from tests.conftest import Runner, text

WINDOWS = """
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.windll.kernel32
    kernel32.GetTickCount64.restype = ctypes.c_uint64
    def ticks(): return kernel32.GetTickCount64()
    def counter():
        value = ctypes.c_longlong()
        kernel32.QueryPerformanceCounter(ctypes.byref(value))
        return value.value
    def wall():
        value = wintypes.FILETIME()
        ctypes.WinDLL("kernel32.dll").GetSystemTimePreciseAsFileTime(ctypes.pointer(value))
        return (value.dwHighDateTime << 32) + value.dwLowDateTime
    print(ticks(), counter(), wall())
"""
LINUX = """
    import ctypes
    class Moment(ctypes.Structure):
        _fields_ = [("seconds", ctypes.c_long), ("rest", ctypes.c_long)]
    libc = ctypes.CDLL(None)
    def ticks():
        value = Moment()
        libc.clock_gettime(1, ctypes.byref(value))
        return value.seconds * 10**9 + value.rest
    def counter():
        value = (ctypes.c_long * 2)()
        ctypes.CDLL("libc.so.6").gettimeofday(value, None)
        return value[0] * 10**6 + value[1]
    def wall():
        value = Moment()
        libc.clock_gettime(ctypes.c_int(0), ctypes.pointer(value))
        return value.seconds * 10**9 + value.rest
    print(ticks(), counter(), wall())
"""
SOURCE = WINDOWS if sys.platform == "win32" else LINUX


def test_ctypes_clocks_are_controlled_and_named(run: Runner) -> None:
    free = run(SOURCE)
    assert free.trace is not None
    sites = {site for control, name, site in free.trace.counts if name.startswith("ctypes ")}
    assert len(sites) == 3
    assert text(free) != text(run(None))
    controlled = text(run(None, "clock"))
    assert controlled == text(run(None, "clock"))
    assert all(int(number) > 0 for number in controlled.split())


def test_ctypes_clock_agrees_with_the_controlled_time_module(run: Runner) -> None:
    source = SOURCE.replace("print(", "import time\n    print(time.time(), ")
    wall, *_, foreign = text(run(source, "clock")).split()
    unit = 10**7 if sys.platform == "win32" else 10**9
    offset = 11_644_473_600 if sys.platform == "win32" else 0
    assert int(foreign) / unit - offset == pytest.approx(float(wall), abs=0.01)


def test_other_ctypes_functions_are_left_alone(run: Runner) -> None:
    source = """
        import ctypes, os, sys
        library = ctypes.windll.kernel32 if sys.platform == "win32" else ctypes.CDLL(None)
        process = library.GetCurrentProcessId if sys.platform == "win32" else library.getpid
        print(process() == os.getpid(), process.errcheck is None or not process.errcheck)
        try:
            library.no_such_function
        except AttributeError:
            print("missing")
    """
    assert text(run(source, "clock")).split() == ["True", "True", "missing"]


def test_calls_without_a_result_do_not_break_the_program(run: Runner) -> None:
    source = """
        import ctypes, sys
        if sys.platform == "win32":
            read, bad = ctypes.windll.kernel32.GetTickCount64, ()
            read.restype = None
        else:
            read, bad = ctypes.CDLL(None).gettimeofday, (None, None)
        read(*bad)
        print("alive")
    """
    assert text(run(source, "clock")) == "alive"
