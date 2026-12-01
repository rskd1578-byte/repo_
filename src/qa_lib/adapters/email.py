"""Outbound email adapters. Keywords depend on ``EmailSender``; config picks the implementation.

``smtp`` covers the local stub and most corporate relays. If the system's inbox is Microsoft 365 /
Gmail with SMTP disabled, add a Graph or Gmail-API sender here; no test changes needed.
"""

from __future__ import annotations

import os
import smtplib
import ssl
from collections.abc import Callable
from email.message import EmailMessage
from typing import Any, Protocol


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None:
        """Deliver the message or raise."""


class SmtpSender:
    def __init__(self, smtp_host: str, smtp_port: int = 25, starttls: bool = False, **_ignored: object) -> None:
        self.host, self.port, self.starttls = smtp_host, int(smtp_port), bool(starttls)
        # Credentials only from the environment (.env locally, GitHub Secrets in CI)
        self.username = os.environ.get("SMTP_USER", "")
        self.password = os.environ.get("SMTP_PASSWORD", "")

    def send(self, message: EmailMessage) -> None:
        with smtplib.SMTP(self.host, self.port, timeout=15) as smtp:
            if self.starttls:
                smtp.starttls(context=ssl.create_default_context())
            if self.username:
                smtp.login(self.username, self.password)
            smtp.send_message(message)


SENDERS: dict[str, Callable[..., EmailSender]] = {"smtp": SmtpSender}


def create_sender(config: dict[str, Any]) -> EmailSender:
    adapter = config.get("adapter", "smtp")
    if adapter not in SENDERS:
        raise ValueError(f"Unknown email adapter '{adapter}'. Known: {', '.join(SENDERS)}")
    return SENDERS[adapter](**{k: v for k, v in config.items() if k != "adapter"})
