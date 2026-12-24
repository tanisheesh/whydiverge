"""Picks a clock, like many projects do."""
try:
    from time import perf_counter as now
except ImportError:
    from time import time as now

__all__ = ["now"]
