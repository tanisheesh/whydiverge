"""Puts the recorder and the controls in place before the program starts."""

from __future__ import annotations

import atexit
import os
import sys
import threading

from whydiverge_rt import (
    TYPE_CHECKING,
    blocking,
    control_clock,
    control_ctypes,
    control_numpy,
    control_os,
    control_random,
    control_threads,
    originals,
)
from whydiverge_rt.config import Config, load
from whydiverge_rt.imports import PostImport
from whydiverge_rt.processes import Processes, claim
from whydiverge_rt.scheduler import Scheduler
from whydiverge_rt.scope import Scope
from whydiverge_rt.sources import Sources
from whydiverge_rt.streams import MAIN, Streams
from whydiverge_rt.tracer import Tracer
from whydiverge_rt.vclock import VirtualClock
from whydiverge_rt.writer import Writer

if TYPE_CHECKING:
    from typing import Any


def _uncovered_modules(scope: Scope) -> list[str]:
    """Extension modules that did not come with Python, and ``ctypes``.

    Patches cannot see inside them, apart from the well-known clocks of ``ctypes``
    and the parts of ``numpy.random`` that are covered.
    """
    found = set()
    for name, module in list(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if not isinstance(file, str) or not file.endswith((".pyd", ".so")):
            continue
        if "site-packages" in file or "dist-packages" in file or scope.name(file) is not None:
            found.add(name)
    if "ctypes" in sys.modules:
        found.add("ctypes")
    return sorted(found)


class Session:
    """Everything that belongs to one traced process."""

    def __init__(self, config: Config) -> None:
        self._config = config
        self._threads_started = 0
        scope = self._scope = Scope(config.roots, config.include)
        path, header = self._next_log()
        self._writer = Writer(path, header, config.max_events)
        self._streams = Streams(scope, self._writer)
        self._sources = Sources(config, scope, self._streams, self._writer)
        self._processes = Processes(
            config.run_dir, int(header["process"]), self._streams, self._writer
        )
        self._tracer: Tracer | None = None
        self._install_controls(config)
        if config.trace == "values":
            from whydiverge_rt.tracer_values import ValueTracer  # noqa: PLC0415 - rarely needed

            self._tracer = ValueTracer(scope, self._streams, self._writer)
        elif config.trace == "control":
            self._tracer = Tracer(scope, self._streams, self._writer)

    def _next_log(self) -> tuple[str, dict[str, Any]]:
        """The first process of a run is the main one and gets number 0."""
        index = claim(self._config.run_dir, "process")
        header = {
            "version": 2,
            "python": sys.version.split()[0],
            "platform": sys.platform,
            "trace": self._config.trace,
            "controls": sorted(self._config.controls),
            "process": index,
        }
        return os.path.join(self._config.run_dir, f"trace-{index}.jsonl.gz"), header

    def _install_controls(self, config: Config) -> None:
        serialise = "threads" in config.controls
        clock = VirtualClock(self._streams.local, shared=serialise)
        hooks = PostImport()
        hooks.install()
        control_threads.install_streams(self._streams, self._scope, clock, self._count_thread)
        control_clock.install(self._sources, clock, hooks)
        scheduler = None
        if serialise:
            scheduler = Scheduler(clock, self.finish)
            control_threads.install_serialisation(scheduler, hooks)
            if hasattr(os, "register_at_fork"):
                os.register_at_fork(after_in_child=scheduler.after_fork)
        elif "clock" in config.controls:
            control_clock.patch_sleep(clock)
        if serialise or "clock" in config.controls:
            blocking.install(clock, scheduler, hooks)
        control_ctypes.CtypesClock(self._sources, clock).install(hooks)
        pool = control_random.EntropyPool(self._streams)
        control_random.install_entropy(self._sources, pool, hooks)
        shared = control_random.RandomControl(self._sources)
        shared.install(hooks)
        numpy = control_numpy.NumpyControl(self._sources)
        numpy.install(hooks)
        control_os.install_dirorder(self._sources, perturb=config.perturb)
        control_os.install_identity(self._sources)
        hooks.when_imported("asyncio.base_events", self._streams.patch_asyncio)
        self._processes.install(hooks, self._after_fork)
        for listener in (pool.reseed, shared.reseed, numpy.reseed):
            self._processes.on_rename(listener)

    def _count_thread(self) -> None:
        self._threads_started += 1

    def _after_fork(self, name: str) -> None:
        """A forked process is a new one: it gets a log, a name and a main stream."""
        self._writer.after_fork(*self._next_log())
        self._streams.reset()
        self._sources.reset()
        self._threads_started = 0
        if self._tracer is not None:
            self._tracer.after_fork()
        self._processes.rename(name)

    def begin(self) -> None:
        """Start tracing and arrange for the log to be closed."""
        # A cache folder written by the first run would change the second one.
        # Set here and not in the environment, so that this package is cached.
        sys.dont_write_bytecode = True
        atexit.register(self.finish)

        def leave(status: int) -> None:
            self.finish()
            originals.os_exit(status)

        os._exit = leave  # type: ignore[assignment]
        if self._tracer is not None:
            self._tracer.install()

    def finish(self) -> None:
        """Stop tracing and write the summary."""
        if self._tracer is not None:
            self._tracer.stop()
        unfinished = [
            index
            for index in self._streams.open
            if self._streams.names[index] != MAIN  # daemon threads and abandoned tasks
        ]
        counts = [[*key, count] for key, count in list(self._sources.counts.items())]
        end: dict[str, Any] = {
            "open": sorted(unfinished),
            "counts": counts,
            "threads": self._threads_started,
            "uncovered": _uncovered_modules(self._scope),
            "thread_count_at_exit": threading.active_count(),
        }
        self._writer.close(end)


def start(config_path: str) -> None:
    """Entry point, called from ``sitecustomize``."""
    Session(load(config_path)).begin()
