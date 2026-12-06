# SPDX-License-Identifier: AGPL-3.0-only
"""Configured persistence for match, bracket and map-pool transactions."""
from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

from .incident_store import PostgresIncidentStore
from .store import JsonFileStore, StoreError, _layout_ok

MATCH_DATABASE = "BIO_MATCH_STORE_DSN"
MATCH_SECTIONS = ("matches",)
MATCH_OPTIONAL_SECTIONS = ("brackets", "map_pools", "series")
SERIES_HISTORY_TABLE = "webapp_seriesauditevent"


def _valid_state(state) -> bool:
    return _layout_ok(state) and all(
        isinstance(state.get(section, {}), dict) for section in MATCH_OPTIONAL_SECTIONS
    )


class PostgresMatchStore(PostgresIncidentStore):
    def __init__(self, dsn: str):
        super().__init__(
            dsn, "webapp_matchorchestrationstate", "webapp_matchorchestrationrecord",
            MATCH_SECTIONS, _valid_state, optional_sections=MATCH_OPTIONAL_SECTIONS, json_columns=True,
            incident_source="match",
        )

    def readiness_target(self):
        target = super().readiness_target()
        return replace(target, additional_tables=(*target.additional_tables, SERIES_HISTORY_TABLE))

    def _series_query(self, statement):
        from psycopg import sql

        return sql.SQL(statement).format(history=sql.Identifier(SERIES_HISTORY_TABLE),
                                         records=sql.Identifier(self._record_table))

    def _load(self, connection, *, for_update=False):
        state = super()._load(connection, for_update=for_update)
        records = state.get("series", {})
        if not records:
            return state
        for record in records.values():
            if "history" in record:
                if record["history"] is not None:
                    raise StoreError("Migrate PostgreSQL series history before using this store")
                record["history"] = []
        events = self._series_query("""
            SELECT event.series_id, event.data FROM {history} AS event
            JOIN {records} AS series
              ON series.section = 'series' AND series.record_key = event.series_id
            ORDER BY event.series_id, event.sequence
        """)
        for series_id, event in connection.execute(events):
            records[series_id]["history"].append(event)
        return state

    @staticmethod
    def _without_series_history(state):
        if "series" not in state:
            return state
        records = {key: {**record, "history": None} if "history" in record else record
                   for key, record in state["series"].items()}
        return {**state, "series": records}

    def _save(self, connection, state, previous):
        records = state.get("series", {})
        old = previous.get("series", {})
        created = sorted(records.keys() - old.keys())
        if created:
            used = self._series_query("SELECT 1 FROM {history} WHERE series_id = ANY(%s) LIMIT 1")
            if connection.execute(used, (created,)).fetchone():
                raise StoreError("A series ID with retained history cannot be reused")
        entries = []
        for series_id, record in records.items():
            history = record.get("history", [])
            prior = old.get(series_id, {}).get("history", [])
            if not isinstance(history, list) or history[:len(prior)] != prior:
                raise StoreError("PostgreSQL series history is append-only")
            entries.extend((series_id, sequence, self._json(event))
                           for sequence, event in enumerate(history[len(prior):], len(prior)))
        if entries:
            insert = self._series_query("INSERT INTO {history} (series_id, sequence, data) VALUES (%s, %s, %s)")
            with connection.cursor() as cursor:
                cursor.executemany(insert, entries)
        super()._save(connection, self._without_series_history(state), self._without_series_history(previous))


def match_store(path: Path) -> JsonFileStore | PostgresMatchStore:
    dsn = os.environ.get(MATCH_DATABASE)
    return PostgresMatchStore(dsn) if dsn else JsonFileStore(path)
