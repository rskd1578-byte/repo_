from __future__ import annotations

import os
import uuid

from robot.api.deco import keyword


class TestDataKeywords:
    """Builders for unique, parallel-safe test data.

    Every generated value is ``<prefix>-<run id>-<random>``. The run id is shared by all pabot
    processes of one run (run.py sets QA_RUN_ID), so everything a run created on a shared
    environment can be found, and cleaned up, by one prefix; the random part keeps values unique.
    """

    __test__ = False  # not a pytest test class

    def __init__(self) -> None:
        self.run_id = os.environ.get("QA_RUN_ID") or uuid.uuid4().hex[:8]

    @keyword
    def unique_id(self, prefix: str = "qa") -> str:
        """Returns ``<prefix>-<run id>-<random>``, e.g. ``cust-1a2b3c4d-9f8e7d6c``."""
        return f"{prefix}-{self.run_id}-{uuid.uuid4().hex[:8]}"

    @keyword
    def build_order_payload(
        self, customer_id: str | None = None, amount: float = 49.99, currency: str = "EUR", **overrides: object
    ) -> dict[str, object]:
        """Valid order request body; override any field, e.g. ``amount=${-1}``."""
        if customer_id is None:  # an explicit empty string is a deliberate negative case
            customer_id = self.unique_id("cust")
        payload: dict[str, object] = {"customerId": customer_id, "amount": amount, "currency": currency}
        payload.update(overrides)
        return payload
