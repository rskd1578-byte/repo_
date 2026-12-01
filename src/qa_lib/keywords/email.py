from __future__ import annotations

import mimetypes
from email.message import EmailMessage
from email.utils import make_msgid
from pathlib import Path
from typing import Any

from robot.api import logger
from robot.api.deco import keyword

from qa_lib.adapters.email import create_sender


class EmailKeywords:
    """Sends input files to the system's ingest mailbox."""

    @keyword
    def send_email_with_attachment(
        self, config: dict[str, Any], attachment: str | Path, subject: str, body: str = "Automated test input"
    ) -> str:
        """Sends ``attachment`` to ``config['to']`` and returns the Message-ID.

        Put the import reference in ``subject`` so the run can be traced in the mailbox. The
        system is then queried by the reference inside the file, never by "latest email".
        """
        path = Path(attachment)
        message = EmailMessage()
        message["From"] = config["from"]
        message["To"] = config["to"]
        message["Subject"] = subject
        message["Message-ID"] = make_msgid(domain="qa.example")
        message.set_content(body)
        maintype, subtype = (mimetypes.guess_type(path.name)[0] or "application/octet-stream").split("/", 1)
        message.add_attachment(path.read_bytes(), maintype=maintype, subtype=subtype, filename=path.name)
        create_sender(dict(config)).send(message)
        logger.info(f"Sent {path.name} to {config['to']} (Message-ID {message['Message-ID']})")
        return str(message["Message-ID"])
