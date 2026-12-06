# SPDX-License-Identifier: AGPL-3.0-only
"""Append-only storage of incident actions alongside mutable worker operations."""
from dataclasses import replace

from .postgres_store import PostgresRecordStore, store_connection
from .store import StoreError


INCIDENT_HISTORY_TABLE = "webapp_incidentauditevent"
INCIDENT_SOURCES = ("match", "queue", "replay", "submission")
INCIDENT_ACTIONS = ("opened", "resolved")
OPENING = ("id", "created_at", "incident_type", "match_id", "tournament_id", "job_id", "job_kind", "attempt_count",
           "submission_id", "team_id")
RESOLUTION = ("resolved_at", "resolved_by", "resolution_reason")


def _fields(incident, fields):
    return {key: incident[key] for key in fields if key in incident}


class PostgresIncidentStore(PostgresRecordStore):
    def __init__(self, *args, incident_source, **kwargs):
        super().__init__(*args, **kwargs)
        self._incident_source = incident_source

    def readiness_target(self):
        target = super().readiness_target()
        return replace(target, additional_tables=(*target.additional_tables, INCIDENT_HISTORY_TABLE))

    def _initial_previous(self, metadata):
        return {**super()._initial_previous(metadata), "incidents": []}

    def _incidents(self, state):
        return state["incidents"]

    @staticmethod
    def _incident_query(statement):
        from psycopg import sql

        return sql.SQL(statement).format(history=sql.Identifier(INCIDENT_HISTORY_TABLE))

    def _save(self, connection, state, previous):
        committed = {row["id"]: row for row in self._incidents(previous)}
        entries = []
        for incident in self._incidents(state):
            incident_id = incident["id"]
            previous_incident = committed.get(incident_id)
            opening = _fields(incident, OPENING)
            if previous_incident is None:
                entries.append((self._incident_source, incident_id, "opened", self._json(opening)))
            elif opening != _fields(previous_incident, OPENING):
                raise StoreError("PostgreSQL incident openings are append-only")

            resolution = _fields(incident, RESOLUTION)
            if previous_incident and previous_incident.get("resolved_at"):
                if resolution != _fields(previous_incident, RESOLUTION):
                    raise StoreError("PostgreSQL incident resolutions are append-only")
            elif incident.get("resolved_at"):
                entries.append((self._incident_source, incident_id, "resolved", self._json(resolution)))

        if entries:
            insert = self._incident_query(
                "INSERT INTO {history} (source, incident_id, action, data) VALUES (%s, %s, %s, %s)"
            )
            with connection.cursor() as cursor:
                cursor.executemany(insert, entries)
        super()._save(connection, state, previous)

    def audit_incidents(self):
        query = self._incident_query("SELECT incident_id, data FROM {history} WHERE source = %s ORDER BY id")
        incidents = {}
        with store_connection(self._dsn) as connection:
            for incident_id, data in connection.execute(query, (self._incident_source,)):
                incidents.setdefault(incident_id, {}).update(data)
        return list(incidents.values())


def incident_audit_rows(store, state):
    return store.audit_incidents() if isinstance(store, PostgresIncidentStore) else state["incidents"]
