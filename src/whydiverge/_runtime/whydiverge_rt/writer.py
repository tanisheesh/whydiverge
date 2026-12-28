"""Writes the event log as gzip-compressed JSON lines.

Line types:

- ``head``: versions and settings
- ``code``: ``[index, file, qualified name, first line]``
- ``stream``: ``[index, logical name]``
- ``process``: logical name of the process, the last one counts
- ``ev``: a chunk of events in the observed global order. An event packs stream,
  code, kind and line into one number. A number up to ``LINE_MASK`` is only a
  line, and the rest is the same as in the event before it in the chunk
- ``read``: ``[control, name, call site]``, written at once when a source is first read
- ``cp``: rolling hash of one stream, used past ``max_events``
- ``end``: written on a clean exit
"""

from __future__ import annotations

import zlib
from _json import encode_basestring_ascii

from whydiverge_rt import TYPE_CHECKING, originals

if TYPE_CHECKING:
    from typing import Any

CHUNK = 16_384
CHECKPOINT = 4_096
STREAM_SHIFT = 44
CODE_SHIFT = 23
KIND_SHIFT = 20
LINE_MASK = (1 << KIND_SHIFT) - 1
LOW_MASK = (1 << CODE_SHIFT) - 1
EVENT_MASK = (1 << STREAM_SHIFT) - 1


_GZIP_FORMAT = 31


def encode(value: Any) -> str:
    """Encode plain data as JSON. The ``json`` package would slow down every run."""
    kind = type(value)
    if kind is int:
        return str(value)
    if kind is str:
        return encode_basestring_ascii(value)
    if kind in (list, tuple):
        return f"[{','.join(map(encode, value))}]"
    if kind is dict:
        pairs = (f"{encode_basestring_ascii(key)}:{encode(item)}" for key, item in value.items())
        return "{" + ",".join(pairs) + "}"
    if kind is bool:
        return "true" if value else "false"
    if value is None:
        return "null"
    raise TypeError(f"cannot encode {kind.__name__}")


class Writer:
    """Collects events from all threads in one list and writes it in chunks."""

    def __init__(self, path: str, header: dict[str, Any], max_events: int) -> None:
        self.buffer: list[Any] = []
        self._pending: list[dict[str, Any]] = []
        self._max_events = max_events
        self._codes: list[tuple[str, str, int]] = [("", "", 0)]  # 0 marks a short event
        self._open(path, header)

    def _open(self, path: str, header: dict[str, Any]) -> None:
        # Unbuffered: a forked child must not write what its parent left in a buffer.
        self._file = open(path, "wb", buffering=0)  # noqa: SIM115 - closed in close()
        self._packer = zlib.compressobj(1, zlib.DEFLATED, _GZIP_FORMAT)
        self._lock = originals.allocate_lock()
        self._written = 0
        self._tails: dict[int, list[int]] = {}
        self._digests: dict[int, tuple[int, int]] = {}
        self._closed = False
        self._line({"t": "head", **header})
        self._save()

    def after_fork(self, path: str, header: dict[str, Any]) -> None:
        """Leave the log to the parent process and start one for this process."""
        self._file.close()
        self.buffer.clear()  # in place, the tracer holds on to the list
        self._pending = [
            {"t": "code", "c": [index, *code]} for index, code in enumerate(self._codes) if index
        ]
        self._open(path, header)

    def _line(self, record: dict[str, Any]) -> None:
        self._file.write(self._packer.compress(f"{encode(record)}\n".encode("ascii")))

    def _save(self) -> None:
        """Hand over all that is packed, so that it outlives a crash of the process."""
        self._file.write(self._packer.flush(zlib.Z_SYNC_FLUSH))

    def add_read(self, key: tuple[str, str, str]) -> None:
        """Note a source that was not read before. Lost if another thread is writing."""
        if self._lock.acquire(False):
            try:
                if not self._closed:
                    self._line({"t": "read", "c": key})
                    self._save()
            finally:
                self._lock.release()

    def add_code(self, index: int, file: str, name: str, first_line: int) -> None:
        """Register a code object. Must be called before its first event."""
        self._codes.append((file, name, first_line))
        self._pending.append({"t": "code", "c": [index, file, name, first_line]})

    def add_stream(self, index: int, name: str) -> None:
        """Register a logical stream."""
        self._pending.append({"t": "stream", "s": [index, name]})

    def add_process_name(self, name: str) -> None:
        """Name this process. The last name counts."""
        self._pending.append({"t": "process", "n": name})

    def maybe_flush(self) -> None:
        """Write a chunk when enough events are waiting."""
        if len(self.buffer) >= CHUNK and self._lock.acquire(False):
            try:
                self._flush(len(self.buffer))
            finally:
                self._lock.release()

    def flush_all(self) -> None:
        """Write everything. Keeps short events in one chunk with the one they refer to."""
        with self._lock:
            self._flush(len(self.buffer))

    def _flush(self, count: int) -> None:
        if self._closed or not count:
            return
        # Copy then delete: both are atomic and other threads only append.
        chunk = self.buffer[:count]
        del self.buffer[:count]
        pending, self._pending = self._pending, []
        for record in pending:
            self._line(record)
        if self._written >= self._max_events:
            self._digest(chunk)
        else:
            self._events(chunk)
            self._written += len(chunk)

    def _events(self, chunk: list[Any]) -> None:
        text = str(chunk)
        if "[" in text[1:]:  # not only numbers
            self._line({"t": "ev", "e": chunk})
        else:  # much faster than encoding them one by one
            self._file.write(self._packer.compress(f'{{"t":"ev","e":{text}}}\n'.encode("ascii")))

    def _digest(self, chunk: list[Any]) -> None:
        context = 0
        for item in chunk:
            if isinstance(item, list | tuple):
                if isinstance(item[0], str):
                    continue
                item = item[0]  # noqa: PLW2901 - only the control part is hashed
            if item <= LINE_MASK:
                item |= context  # noqa: PLW2901
            context = item & ~LOW_MASK
            self._tails.setdefault(item >> STREAM_SHIFT, []).append(item & EVENT_MASK)
        for stream, tail in self._tails.items():
            while len(tail) >= CHECKPOINT:
                self._checkpoint(stream, tail[:CHECKPOINT])
                del tail[:CHECKPOINT]

    def _checkpoint(self, stream: int, events: list[int]) -> None:
        count, digest = self._digests.get(stream, (0, 0))
        for event in events:
            name = "|".join(map(str, self._codes[event >> CODE_SHIFT]))
            rest = event & LOW_MASK
            digest = zlib.crc32(f"{name}|{rest}".encode(), digest)
        count += len(events)
        self._digests[stream] = (count, digest)
        self._line({"t": "cp", "s": stream, "n": count, "h": digest})

    def close(self, end: dict[str, Any]) -> None:
        """Write everything that is left and the closing record."""
        with self._lock:
            if self._closed:
                return
            self._flush(len(self.buffer))
            for stream, tail in self._tails.items():
                if tail:
                    self._checkpoint(stream, tail)
            for record in self._pending:
                self._line(record)
            self._line({"t": "end", **end})
            self._file.write(self._packer.flush())
            self._file.close()
            self._closed = True
