# SPDX-License-Identifier: AGPL-3.0-only
"""PostgreSQL transactions for a state object with independent record sections."""
from __future__ import annotations

import copy
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field

from backend.match_orchestrator.store import StoreError, StoreUnavailable


@contextmanager
def store_connection(dsn: str):
    from psycopg import OperationalError, connect

    try:
        with connect(dsn, connect_timeout=3) as connection:
            yield connection
    except OperationalError:
        raise StoreUnavailable("The PostgreSQL store is unavailable") from None


@dataclass(frozen=True)
class PostgresReadinessTarget:
    dsn: str = field(repr=False)
    record_table: str
    state_table: str | None = None
    additional_tables: tuple[str, ...] = ()


def postgres_targets_ready(targets: list[PostgresReadinessTarget]) -> bool:
    if not targets:
        return True
    try:
        from psycopg import DatabaseError, sql
    except ImportError:
        return False

    groups = {}
    for target in targets:
        groups.setdefault(target.dsn, []).append(target)
    try:
        for dsn, group in groups.items():
            with store_connection(dsn) as probe:
                probe.execute("SET LOCAL statement_timeout = 2000")
                for target in group:
                    # Resolve tables and read grants without reading private business data.
                    for table in (target.record_table, *target.additional_tables):
                        probe.execute(sql.SQL("SELECT * FROM {} LIMIT 0").format(sql.Identifier(table)))
                    if target.state_table and not probe.execute(sql.SQL(
                        "SELECT EXISTS (SELECT metadata FROM {} WHERE id = 1)"
                    ).format(sql.Identifier(target.state_table))).fetchone()[0]:
                        return False
    except (DatabaseError, StoreUnavailable):
        return False
    return True


class PostgresRecordStore:
    def __init__(self, dsn: str, state_table: str, record_table: str, sections: tuple[str, ...],
                 validate: Callable[[object], bool], *, optional_sections: tuple[str, ...] = (),
                 json_columns: bool = False, audit_table: str | None = None):
        self._dsn = dsn
        self._state_table = state_table
        self._record_table = record_table
        self._sections = sections
        self._optional_sections = optional_sections
        self._validate = validate
        self._json_columns = json_columns
        self._audit_table = audit_table
        # Legacy JSON can contain escaped NULs outside audit. A null marker makes
        # an old adapter reject that document without using a JSONB constraint.
        self._audit_marker = None if json_columns else []

    def readiness_target(self) -> PostgresReadinessTarget:
        additional = (self._audit_table,) if self._audit_table else ()
        return PostgresReadinessTarget(self._dsn, self._record_table, self._state_table, additional)

    def _json(self, value):
        from psycopg.types.json import Json, Jsonb

        return Json(value) if self._json_columns else Jsonb(value)

    def _query(self, statement):
        from psycopg import sql

        tables = {"state": self._state_table, "records": self._record_table, "audit": self._audit_table}
        return sql.SQL(statement).format(**{name: sql.Identifier(table) for name, table in tables.items() if table})

    def _check_state(self, state):
        if not self._validate(state):
            raise StoreError("Unrecognized PostgreSQL state layout")

    def _load(self, connection, *, for_update: bool = False):
        statement = "SELECT metadata FROM {state} WHERE id = 1"
        if for_update:
            statement += " FOR UPDATE"
        row = connection.execute(self._query(statement)).fetchone()
        if row is None:
            raise StoreError("Initialize the PostgreSQL store with an explicit import")
        metadata, = row
        if not isinstance(metadata, dict):
            raise StoreError("Unrecognized PostgreSQL state layout")
        state = {**metadata, **{section: {} for section in self._sections}}
        if self._audit_table:
            if "audit" not in metadata or metadata["audit"] != self._audit_marker:
                raise StoreError("Migrate PostgreSQL audit history before using this store")
            state["audit"] = [entry for (entry,) in connection.execute(
                self._query("SELECT data FROM {audit} ORDER BY sequence")
            )]
        records = connection.execute(self._query("SELECT section, record_key, data FROM {records}"))
        for section, key, value in records:
            if not isinstance(state.get(section), dict):
                raise StoreError("Unrecognized PostgreSQL record section")
            state[section][key] = value
        self._check_state(state)
        return state

    def _metadata(self, state):
        # Keep an empty marker when an optional record section is present.
        metadata = {key: {} if key in self._optional_sections else value for key, value in state.items()
                    if key not in self._sections}
        if self._audit_table:
            metadata["audit"] = self._audit_marker
        return metadata

    def _append_audit(self, connection, state, previous):
        prior = previous["audit"]
        events = state["audit"]
        start = len(prior)
        if events[:start] != prior:
            raise StoreError("PostgreSQL audit history is append-only")
        if start < len(events):
            insert = self._query("INSERT INTO {audit} (sequence, data) VALUES (%s, %s)")
            with connection.cursor() as cursor:
                cursor.executemany(insert, ((position, self._json(event))
                                             for position, event in enumerate(events[start:], start)))

    def _save(self, connection, state, previous):
        if self._audit_table:
            self._append_audit(connection, state, previous)
        metadata = self._metadata(state)
        previous_metadata = self._metadata(previous)
        if metadata != previous_metadata:
            connection.execute(self._query("UPDATE {state} SET metadata = %s WHERE id = 1"), (self._json(metadata),))
        delete = self._query("DELETE FROM {records} WHERE section = %s AND record_key = %s")
        upsert = self._query(
            "INSERT INTO {records} (state_id, section, record_key, data) VALUES (1, %s, %s, %s) "
            "ON CONFLICT (section, record_key) DO UPDATE SET data = EXCLUDED.data"
        )
        with connection.cursor() as cursor:
            for section in (*self._sections, *self._optional_sections):
                current = state.get(section, {})
                old = previous.get(section, {})
                cursor.executemany(delete, ((section, key) for key in old.keys() - current.keys()))
                cursor.executemany(
                    upsert,
                    ((section, key, self._json(value)) for key, value in current.items() if key not in old or value != old[key]),
                )

    def _initial_previous(self, metadata):
        return {**metadata, "audit": []} if self._audit_table else metadata

    def initialize(self, state: dict) -> bool:
        """Copy a legacy snapshot. Return false if the same state was already imported."""

        self._check_state(state)
        metadata = self._metadata(state)
        with store_connection(self._dsn) as connection:
            inserted = connection.execute(
                self._query("INSERT INTO {state} (id, metadata) VALUES (1, %s) ON CONFLICT DO NOTHING"),
                (self._json(metadata),),
            ).rowcount
            if not inserted:
                if self._load(connection, for_update=True) != state:
                    raise StoreError("The PostgreSQL store already contains different state")
                return False
            if self._audit_table and connection.execute(self._query("SELECT 1 FROM {audit} LIMIT 1")).fetchone():
                raise StoreError("Restore the PostgreSQL state associated with the existing audit history")
            self._save(connection, state, self._initial_previous(metadata))
            return True

    @contextmanager
    def transaction(self):
        with store_connection(self._dsn) as connection:
            state = self._load(connection, for_update=True)
            previous = copy.deepcopy(state)
            yield state
            if state != previous:
                self._check_state(state)
                self._save(connection, state, previous)

    def snapshot(self) -> dict:
        with store_connection(self._dsn) as connection:
            # Keep both queries on one committed version while allowing concurrent writers.
            connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            return self._load(connection)
