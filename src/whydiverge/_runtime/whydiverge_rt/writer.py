"""Writes the event log as gzip-compressed JSON lines.

Line types:

- ``head``: versions and settings
- ``code``: ``[index, file, qualified name, first line]``
- ``stream``: ``[index, logical name]``
- ``ev``: a chunk of events in the observed global order
- ``cp``: rolling hash of one stream, used past ``max_events``
- ``end``: written on a clean exit
"""

from __future__ import annotations

import zlib
from _json import encode_basestring_ascii

from whydiverge_rt import originals

TYPE_CHECKING = False
if TYPE_CHECKING:
    from typing import Any

CHUNK = 16_384
CHECKPOINT = 4_096
STREAM_SHIFT = 44
CODE_SHIFT = 23
KIND_SHIFT = 20
LINE_MASK = (1 << KIND_SHIFT) - 1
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
        self._file = open(path, "wb")  # noqa: SIM115 - closed in close()
        self._packer = zlib.compressobj(1, zlib.DEFLATED, _GZIP_FORMAT)
        self._lock = originals.allocate_lock()
        self._max_events = max_events
        self._written = 0
        self._codes: list[str] = []
        self._tails: dict[int, list[int]] = {}
        self._digests: dict[int, tuple[int, int]] = {}
        self._closed = False
        self._line({"t": "head", **header})

    def _line(self, record: dict[str, Any]) -> None:
        self._file.write(self._packer.compress(f"{encode(record)}\n".encode("ascii")))

    def add_code(self, index: int, file: str, name: str, first_line: int) -> None:
        """Register a code object. Must be called before its first event."""
        self._codes.append(f"{file}|{name}|{first_line}")
        self._pending.append({"t": "code", "c": [index, file, name, first_line]})

    def add_stream(self, index: int, name: str) -> None:
        """Register a logical stream."""
        self._pending.append({"t": "stream", "s": [index, name]})

    def maybe_flush(self) -> None:
        """Write a chunk when enough events are waiting."""
        if len(self.buffer) >= CHUNK and self._lock.acquire(False):
            try:
                self._flush(CHUNK)
            finally:
                self._lock.release()

    def _flush(self, count: int) -> None:
        if self._closed:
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
            self._line({"t": "ev", "e": chunk})
            self._written += len(chunk)

    def _digest(self, chunk: list[Any]) -> None:
        for item in chunk:
            if isinstance(item, list | tuple):
                if isinstance(item[0], str):
                    continue
                item = item[0]  # noqa: PLW2901 - only the control part is hashed
            self._tails.setdefault(item >> STREAM_SHIFT, []).append(item & EVENT_MASK)
        for stream, tail in self._tails.items():
            while len(tail) >= CHECKPOINT:
                self._checkpoint(stream, tail[:CHECKPOINT])
                del tail[:CHECKPOINT]

    def _checkpoint(self, stream: int, events: list[int]) -> None:
        count, digest = self._digests.get(stream, (0, 0))
        for event in events:
            name = self._codes[event >> CODE_SHIFT]
            rest = event & ((1 << CODE_SHIFT) - 1)
            digest = zlib.crc32(f"{name}|{rest}".encode(), digest)
        count += len(events)
        self._digests[stream] = (count, digest)
        self._line({"t": "cp", "s": stream, "n": count, "h": digest})

    def close(self, end: dict[str, Any]) -> None:
        """Write everything that is left and the closing record."""
        with self._lock:
            if self._closed:
                return
            while self.buffer:
                self._flush(CHUNK)
            for stream, tail in self._tails.items():
                if tail:
                    self._checkpoint(stream, tail)
            for record in self._pending:
                self._line(record)
            self._line({"t": "end", **end})
            self._file.write(self._packer.flush())
            self._file.close()
            self._closed = True
