# SPDX-License-Identifier: AGPL-3.0-only
"""Durable handoff receipts for alerts about failed email deliveries."""
from __future__ import annotations

import math
import os
import re
from pathlib import Path

from backend.match_orchestrator.postgres_store import PostgresReadinessTarget, store_connection
from backend.match_orchestrator.store import JsonFileStore, StoreError

POSTGRES_ENV = "BIO_EMAIL_ALERT_RECEIPTS_DSN"
RECEIPT_TABLE = "webapp_emailalertreceipt"


class FileEmailAlertReceipts(JsonFileStore):
    _empty = staticmethod(lambda: {"schema": 1, "delivered": {}})
    _layout_ok = staticmethod(lambda state: isinstance(state, dict) and state.get("schema") == 1
                              and isinstance(state.get("delivered"), dict))

    def delivered(self) -> set[str]:
        return set(self.snapshot()["delivered"])

    def record(self, delivery_id: str, received_at: float) -> None:
        with self.transaction() as state:
            state["delivered"].setdefault(delivery_id, received_at)


class PostgresEmailAlertReceipts:
    def __init__(self, dsn: str):
        self._dsn = dsn

    def readiness_target(self) -> PostgresReadinessTarget:
        return PostgresReadinessTarget(self._dsn, RECEIPT_TABLE)

    def delivered(self) -> set[str]:
        with store_connection(self._dsn) as connection:
            return {delivery_id for delivery_id, in connection.execute(
                f"SELECT delivery_id FROM {RECEIPT_TABLE}"
            )}

    def record(self, delivery_id: str, received_at: float) -> None:
        self.import_receipts({delivery_id: received_at})

    def import_receipts(self, receipts: dict[str, float]) -> int:
        if not receipts:
            return 0
        for delivery_id, received_at in receipts.items():
            if not re.fullmatch(r"n-[a-f0-9]{24}", delivery_id) or type(received_at) not in (int, float):
                raise StoreError("Invalid email alert receipt")
            try:
                finite = math.isfinite(received_at)
            except OverflowError:
                finite = False
            if not finite:
                raise StoreError("Invalid email alert receipt timestamp")
        with store_connection(self._dsn) as connection, connection.cursor() as cursor:
            cursor.executemany(
                f"INSERT INTO {RECEIPT_TABLE} (delivery_id, received_at) VALUES (%s, %s) "
                "ON CONFLICT (delivery_id) DO NOTHING",
                receipts.items(),
            )
            return cursor.rowcount


def email_alert_receipts(data_dir: Path) -> FileEmailAlertReceipts | PostgresEmailAlertReceipts:
    dsn = os.environ.get(POSTGRES_ENV)
    return PostgresEmailAlertReceipts(dsn) if dsn else FileEmailAlertReceipts(data_dir / "email-alerts.json")
