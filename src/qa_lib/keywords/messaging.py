from __future__ import annotations

import time
from typing import Any

from robot.api import logger
from robot.api.deco import keyword

from qa_lib.adapters.messaging import EventSource, create_source


class MessagingKeywords:
    """Asserting on asynchronous events without sleeps: start listening, act, then wait for a match."""

    def __init__(self) -> None:
        self._source: EventSource | None = None
        self._buffer: list[dict[str, Any]] = []

    @keyword
    def start_listening_for_events(self, config: dict[str, Any]) -> None:
        """Connect using the ``${MESSAGING}`` config and discard anything already published."""
        self._source = create_source(dict(config))
        self._source.poll()
        self._buffer.clear()

    @keyword
    def wait_for_event(self, timeout: str | float = 10, **expected: object) -> dict[str, Any]:
        """Waits until an event whose fields equal ``expected`` arrives, returns it.

        Example: ``${event}=    Wait For Event    type=OrderCreated    orderId=${id}``
        """
        if self._source is None:
            raise RuntimeError("Call 'Start Listening For Events' first")
        deadline = time.monotonic() + float(timeout)
        while True:
            self._buffer.extend(self._source.poll())
            for event in self._buffer:
                if all(str(event.get(k)) == str(v) for k, v in expected.items()):
                    logger.info(f"Matched event: {event}")
                    return event
            if time.monotonic() >= deadline:
                raise AssertionError(f"No event matching {expected} within {timeout}s. Seen: {self._buffer[-10:]}")
            time.sleep(0.25)
