"""Reads the clock of the system library through ctypes, as some packages do."""

import ctypes
import sys

if sys.platform == "win32":
    now = ctypes.c_longlong()
    ctypes.windll.kernel32.QueryPerformanceCounter(ctypes.byref(now))  # CAUSE: clock
    print("ticks", now.value)
else:
    parts = (ctypes.c_long * 2)()
    ctypes.CDLL(None).clock_gettime(1, ctypes.byref(parts))  # CAUSE: clock
    print("ticks", parts[1])
