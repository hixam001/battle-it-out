# SPDX-License-Identifier: AGPL-3.0-only
"""Configured persistence for match, bracket and map-pool transactions."""
from __future__ import annotations

import os
from pathlib import Path

from .postgres_store import PostgresRecordStore
from .store import JsonFileStore, _layout_ok

MATCH_DATABASE = "BIO_MATCH_STORE_DSN"
MATCH_SECTIONS = ("matches",)
MATCH_OPTIONAL_SECTIONS = ("brackets", "map_pools", "series")


def _valid_state(state) -> bool:
    return _layout_ok(state) and all(
        isinstance(state.get(section, {}), dict) for section in MATCH_OPTIONAL_SECTIONS
    )


class PostgresMatchStore(PostgresRecordStore):
    def __init__(self, dsn: str):
        super().__init__(
            dsn, "webapp_matchorchestrationstate", "webapp_matchorchestrationrecord",
            MATCH_SECTIONS, _valid_state, optional_sections=MATCH_OPTIONAL_SECTIONS, json_columns=True,
        )


def match_store(path: Path) -> JsonFileStore | PostgresMatchStore:
    dsn = os.environ.get(MATCH_DATABASE)
    return PostgresMatchStore(dsn) if dsn else JsonFileStore(path)
