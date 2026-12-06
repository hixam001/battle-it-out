# SPDX-License-Identifier: AGPL-3.0-only
"""File and PostgreSQL persistence for notification transactions."""
from __future__ import annotations

from backend.match_orchestrator.postgres_store import PostgresRecordStore
from backend.match_orchestrator.store import JsonFileStore

SCHEMA = 1
NOTIFICATION_DATABASE = "BIO_NOTIFICATION_STORE_DSN"
RECORD_SECTIONS = ("notifications", "inbox", "preferences", "deliveries")


def empty_state() -> dict:
    return {"schema": SCHEMA, "notifications": {}, "inbox": {}, "preferences": {}, "deliveries": {}, "audit": []}


def _state_ok(state) -> bool:
    return isinstance(state, dict) and state.get("schema") == SCHEMA and all(
        isinstance(state.get(key), dict) for key in RECORD_SECTIONS
    ) and isinstance(state.get("audit"), list) and isinstance(state.get("announcement_receipts", {}), dict)


class NotificationStore(JsonFileStore):
    _empty = staticmethod(empty_state)
    _layout_ok = staticmethod(_state_ok)


class PostgresNotificationStore(PostgresRecordStore):
    def __init__(self, dsn: str):
        super().__init__(
            dsn, "webapp_notificationstate", "webapp_notificationstorerecord", RECORD_SECTIONS, _state_ok,
            audit_table="webapp_notificationauditevent",
        )
