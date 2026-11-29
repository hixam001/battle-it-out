# SPDX-License-Identifier: AGPL-3.0-only
"""File and PostgreSQL persistence for notification transactions."""
from __future__ import annotations

import copy
from contextlib import contextmanager

from backend.match_orchestrator.store import JsonFileStore, StoreError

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


def _check_state(state):
    if not _state_ok(state):
        raise StoreError("Unrecognized notification store layout")


class PostgresNotificationStore:
    def __init__(self, dsn: str):
        self._dsn = dsn

    def _connect(self):
        from psycopg import connect

        return connect(self._dsn, connect_timeout=3)

    @staticmethod
    def _load(connection, metadata):
        if not isinstance(metadata, dict):
            raise StoreError("Unrecognized notification store layout")
        state = {**metadata, **{section: {} for section in RECORD_SECTIONS}}
        records = connection.execute(
            "SELECT section, record_key, data FROM webapp_notificationstorerecord"
        )
        for section, key, row in records:
            state[section][key] = row
        _check_state(state)
        return state

    def _load_locked(self, connection):
        row = connection.execute("SELECT metadata FROM webapp_notificationstate WHERE id = 1 FOR UPDATE").fetchone()
        if row is None:
            raise StoreError("Initialize the PostgreSQL notification store with an explicit import")
        return self._load(connection, row[0])

    @staticmethod
    def _save(connection, state, previous):
        from psycopg.types.json import Jsonb

        metadata = {key: value for key, value in state.items() if key not in RECORD_SECTIONS}
        previous_metadata = {key: value for key, value in previous.items() if key not in RECORD_SECTIONS}
        if metadata != previous_metadata:
            connection.execute("UPDATE webapp_notificationstate SET metadata = %s WHERE id = 1", (Jsonb(metadata),))
        with connection.cursor() as cursor:
            for section in RECORD_SECTIONS:
                current = state[section]
                old = previous.get(section, {})
                cursor.executemany(
                    "DELETE FROM webapp_notificationstorerecord WHERE section = %s AND record_key = %s",
                    ((section, key) for key in old.keys() - current.keys()),
                )
                cursor.executemany(
                    "INSERT INTO webapp_notificationstorerecord (state_id, section, record_key, data) "
                    "VALUES (1, %s, %s, %s) "
                    "ON CONFLICT (section, record_key) DO UPDATE SET data = EXCLUDED.data",
                    ((section, key, Jsonb(value)) for key, value in current.items() if key not in old or value != old[key]),
                )

    def initialize(self, state: dict) -> bool:
        """Copy a legacy snapshot once. Return false when the same snapshot already exists."""
        from psycopg.types.json import Jsonb

        _check_state(state)
        with self._connect() as connection:
            inserted = connection.execute(
                "INSERT INTO webapp_notificationstate (id, metadata) VALUES (1, %s) ON CONFLICT DO NOTHING",
                (Jsonb({"schema": state["schema"]}),),
            ).rowcount
            if not inserted:
                if self._load_locked(connection) != state:
                    raise StoreError("The PostgreSQL notification store already contains different state")
                return False
            self._save(connection, state, {"schema": state["schema"]})
            return True

    @contextmanager
    def transaction(self):
        with self._connect() as connection:
            state = self._load_locked(connection)
            previous = copy.deepcopy(state)
            yield state
            if state != previous:
                _check_state(state)
                self._save(connection, state, previous)

    def snapshot(self) -> dict:
        with self._connect() as connection:
            return self._load_locked(connection)
