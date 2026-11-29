# SPDX-License-Identifier: AGPL-3.0-only
"""Read-only probes for the configured PostgreSQL service adapters."""
import os
from functools import partial
from pathlib import Path

from backend.match_orchestrator import match_store as M, replays as P
from backend.match_orchestrator.postgres_store import PostgresReadinessTarget
from backend.notifications.store import NOTIFICATION_DATABASE, PostgresNotificationStore
from backend.registration import registration as G
from backend.submission_registry import registry as R
from backend.tournaments import tournaments as T
from backend.work_queue import jobs as J

from .email_alert_receipts import POSTGRES_ENV, PostgresEmailAlertReceipts


def service_postgres_targets(data_dir: Path | str, *, include_email_alerts: bool = False) -> list[PostgresReadinessTarget]:
    stores = [
        (J.QUEUE_DATABASE, J.PostgresQueueStore),
        (NOTIFICATION_DATABASE, PostgresNotificationStore),
        (T.TOURNAMENT_DATABASE, T.PostgresTournamentStore),
        (G.REGISTRATION_DATABASE, G.PostgresRosterStore),
        (R.REGISTRY_DATABASE, R.PostgresRegistryStore),
        (P.REPLAY_INDEX_DATABASE, partial(P.PostgresReplayIndex, path=Path(data_dir) / "replays.json")),
        (M.MATCH_DATABASE, M.PostgresMatchStore),
    ]
    if include_email_alerts:
        stores.append((POSTGRES_ENV, PostgresEmailAlertReceipts))
    return [factory(dsn).readiness_target() for env, factory in stores if (dsn := os.environ.get(env))]
