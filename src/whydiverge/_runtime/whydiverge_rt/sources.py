"""Observes reads of non-deterministic sources and decides who gets a controlled value."""

from __future__ import annotations

from whydiverge_rt import TYPE_CHECKING
from whydiverge_rt.config import Config
from whydiverge_rt.scope import Scope
from whydiverge_rt.streams import Streams
from whydiverge_rt.values import summarise
from whydiverge_rt.writer import Writer

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

_MAX_LOGGED = 50_000


class Sources:
    """Wraps source functions. Every wrapper logs the read and its call site."""

    def __init__(self, config: Config, scope: Scope, streams: Streams, writer: Writer) -> None:
        self._config = config
        self._scope = scope
        self._streams = streams
        self._writer = writer
        self.reset()

    def reset(self) -> None:
        """Forget all reads, for a forked process."""
        self._logged = 0
        self.counts: dict[tuple[str, str, str], int] = {}

    def active(self, control: str) -> bool:
        """Is this control switched on for at least some call sites?"""
        return control in self._config.controls

    def controlled(self, control: str, site: str) -> bool:
        """Should a read at ``site`` get the controlled value?"""
        if control not in self._config.controls:
            return False
        sites = self._config.sites.get(control)
        return sites is None or site in sites

    def site(self) -> tuple[str, str]:
        """The in-scope call site of the source that is being read."""
        return self._scope.call_site(3)

    def log(self, control: str, name: str, site: str, via: str, value: str) -> None:
        """Count a read and append it to the event log."""
        key = (control, name, site or f"<{via}>")
        if key not in self.counts:
            self._writer.add_read(key)
        self.counts[key] = self.counts.get(key, 0) + 1
        if self._logged < _MAX_LOGGED:
            self._logged += 1
            stream = self._streams.current()
            self._writer.buffer.append(["src", stream, control, name, site, via, value])

    def wrap(
        self,
        control: str,
        name: str,
        real: Callable[..., Any],
        fake: Callable[..., Any],
        show: Callable[[Any], str] = summarise,
    ) -> Callable[..., Any]:
        """Return a function that logs each read and picks ``real`` or ``fake``."""

        def source(*args: Any, **kwargs: Any) -> Any:
            site, via = self._scope.call_site()
            chosen = fake if self.controlled(control, site) else real
            value = chosen(*args, **kwargs)
            self.log(control, name, site, via, show(value))
            return value

        return source
