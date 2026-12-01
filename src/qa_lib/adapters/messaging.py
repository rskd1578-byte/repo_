"""Messaging adapters. Keywords talk to the ``EventSource`` protocol, never to a broker client.

Swapping the stub feed for Kafka (or RabbitMQ, SQS...) is a config change, not a test change.
"""

from __future__ import annotations

import json
import os
import urllib.request
from collections.abc import Callable
from typing import Any, Protocol, cast


class EventSource(Protocol):
    def poll(self) -> list[dict[str, Any]]:
        """Return events received since the previous call."""


class HttpFeedSource:
    """Reads the stub SUT's /_stub/events feed (local runs)."""

    def __init__(self, events_url: str, **_ignored: object) -> None:
        self.url = events_url
        self._seen = 0

    def poll(self) -> list[dict[str, Any]]:
        with urllib.request.urlopen(self.url, timeout=5) as resp:  # noqa: S310 - local stub URL from config
            events = cast(list[dict[str, Any]], json.loads(resp.read()))
        new, self._seen = events[self._seen :], len(events)
        return new


class KafkaSource:
    """Consumes a topic with a throw-away consumer group. Needs ``pip install .[kafka]``."""

    def __init__(self, bootstrap_servers: str, topic: str, **_ignored: object) -> None:
        from confluent_kafka import Consumer  # noqa: PLC0415 - optional dependency, only for the kafka adapter

        conf = {
            "bootstrap.servers": bootstrap_servers,
            "group.id": f"qa-robot-{os.getpid()}",
            "auto.offset.reset": "latest",
            "enable.auto.commit": False,
        }
        if os.environ.get("KAFKA_SASL_USERNAME"):
            conf.update(
                {
                    "security.protocol": "SASL_SSL",
                    "sasl.mechanisms": "PLAIN",
                    "sasl.username": os.environ["KAFKA_SASL_USERNAME"],
                    "sasl.password": os.environ.get("KAFKA_SASL_PASSWORD", ""),
                }
            )
        self._consumer = Consumer(conf)
        self._consumer.subscribe([topic])

    def poll(self) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        for msg in self._consumer.consume(num_messages=100, timeout=1.0):
            if msg.error() is None:
                events.append(json.loads(msg.value()))
        return events


ADAPTERS: dict[str, Callable[..., EventSource]] = {"http": HttpFeedSource, "kafka": KafkaSource}


def create_source(config: dict[str, Any]) -> EventSource:
    adapter = config.get("adapter", "http")
    if adapter not in ADAPTERS:
        raise ValueError(f"Unknown messaging adapter '{adapter}'. Known: {', '.join(ADAPTERS)}")
    settings = {k: v for k, v in config.items() if k != "adapter"}
    return ADAPTERS[adapter](**settings)
