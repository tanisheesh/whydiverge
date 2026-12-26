"""Logical identities for the processes of a run.

A process is named like a thread: by the line of its parent that started it and
how many processes that line had already started. The order in which processes
come up is up to the operating system, so it cannot be used.
"""

from __future__ import annotations

import _thread
import os
import sys
import zlib

from whydiverge_rt import TYPE_CHECKING
from whydiverge_rt.imports import PostImport
from whydiverge_rt.streams import MAIN, Streams
from whydiverge_rt.writer import Writer

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

_VARIABLE = "WHYDIVERGE_PROCESS"
_CONFIG = "WHYDIVERGE_CONFIG"
_ENV_POSITION = 6  # of ``env`` in ``Popen._execute_child``, after ``self``


def claim(run_dir: str, name: str) -> int:
    """Take the next free number for ``name`` among all processes of the run."""
    index = 0
    while True:
        try:
            handle = os.open(os.path.join(run_dir, f"{name}-{index}"), os.O_CREAT | os.O_EXCL)
        except FileExistsError:
            index += 1
        else:
            os.close(handle)
            return index


def _describe_command() -> str:
    """For processes whose parent did not name them, for example behind ``os.system``."""
    text = " ".join(os.path.basename(part) for part in sys.orig_argv[1:])
    return "?" + "".join(" " if letter.isdigit() else letter for letter in text)[:80].strip()


class Processes:
    """Names this process and those that it starts."""

    def __init__(self, run_dir: str, index: int, streams: Streams, writer: Writer) -> None:
        self._run_dir = run_dir
        self._streams = streams
        self._writer = writer
        self._pending = _Pending()
        self._listeners: list[Callable[[str], None]] = []
        # Removed, or a grandchild that nobody named would call itself the same.
        given = os.environ.pop(_VARIABLE, "")
        self.name = MAIN
        if index:
            self.rename(given or _describe_command())

    def on_rename(self, listener: Callable[[str], None]) -> None:
        """Tell ``listener`` the name of this process, now and when it changes."""
        self._listeners.append(listener)
        if self.name != MAIN:
            listener(self.name)

    def rename(self, name: str) -> None:
        """Use ``name``, with a number if another process of the run has it."""
        number = claim(self._run_dir, f"process-name-{zlib.crc32(name.encode()):08x}")
        self.name = f"{name}~{number}" if number else name
        self._writer.add_process_name(self.name)
        for listener in self._listeners:
            listener(self.name)

    def next_child(self) -> str:
        """Name for a process that the current stream is about to start."""
        name = self._streams.next_name("process")
        if self.name != MAIN:
            name = f"{self.name} > {name}"
        self._writer.buffer.append(["proc", self._streams.current(), name])
        return name

    def install(self, hooks: PostImport, after_fork: Callable[[str], None]) -> None:
        """Hand every new Python process its name."""
        hooks.when_imported("subprocess", self._patch_subprocess)
        hooks.when_imported("multiprocessing.process", self._patch_start)
        hooks.when_imported("multiprocessing.spawn", self._patch_spawn)
        if hasattr(os, "register_at_fork"):
            os.register_at_fork(
                before=self._before_fork,
                after_in_parent=self._forget,
                after_in_child=lambda: self._in_child(after_fork),
            )

    def _patch_subprocess(self, module: Any) -> None:
        original = module.Popen._execute_child
        pending = self._pending

        def execute_child(popen: Any, *args: Any) -> Any:
            env = args[_ENV_POSITION]
            env = dict(os.environ if env is None else env)
            if _CONFIG in env:
                env[_VARIABLE] = self.next_child()
            pending.replaces_itself = True
            try:
                return original(popen, *args[:_ENV_POSITION], env, *args[_ENV_POSITION + 1 :])
            finally:
                pending.replaces_itself = False

        module.Popen._execute_child = execute_child

    def _patch_start(self, module: Any) -> None:
        original = module.BaseProcess.start
        pending = self._pending

        def start(process: Any) -> None:
            pending.name = self.next_child()
            try:
                original(process)
            finally:
                pending.name = ""

        module.BaseProcess.start = start

    def _patch_spawn(self, module: Any) -> None:
        """New interpreters of ``multiprocessing`` get their name with their first message."""
        original_data, original_prepare = module.get_preparation_data, module.prepare
        pending = self._pending

        def get_preparation_data(name: str) -> dict[str, Any]:
            data: dict[str, Any] = original_data(name)
            return {**data, _VARIABLE: pending.name} if pending.name else data

        def prepare(data: dict[str, Any]) -> None:
            if data.get(_VARIABLE):
                self.rename(data[_VARIABLE])
            original_prepare(data)

        module.get_preparation_data, module.prepare = get_preparation_data, prepare

    def _before_fork(self) -> None:
        if not self._pending.replaces_itself and not self._pending.name:
            self._pending.name = self.next_child()
            self._pending.forked = True

    def _forget(self) -> None:
        if self._pending.forked:
            self._pending.name, self._pending.forked = "", False

    def _in_child(self, after_fork: Callable[[str], None]) -> None:
        if self._pending.replaces_itself:
            return  # about to run another program
        name = self._pending.name
        self._pending.name, self._pending.forked = "", False
        after_fork(name)


class _Pending(_thread._local):
    """What this thread is starting right now."""

    name: str = ""
    forked: bool = False
    replaces_itself: bool = False
