# SPDX-License-Identifier: AGPL-3.0-only
"""Copy handoff receipts from the existing private service store to PostgreSQL."""
import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from psycopg import Error

from backend.match_orchestrator.store import StoreError
from backend.services.email_alert_receipts import (
    FileEmailAlertReceipts, POSTGRES_ENV, PostgresEmailAlertReceipts,
)


class Command(BaseCommand):
    help = 'Import existing private email-alert handoff receipts into PostgreSQL.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path, help='Existing email-alerts.json file')

    def handle(self, **options):
        source = options['source']
        dsn = os.environ.get(POSTGRES_ENV)
        if not dsn:
            raise CommandError(f'Configure {POSTGRES_ENV} for the migrated PostgreSQL database.')
        if not source.is_file():
            raise CommandError('The existing email-alert receipt file is required.')
        try:
            receipts = FileEmailAlertReceipts(source).snapshot()['delivered']
            inserted = PostgresEmailAlertReceipts(dsn).import_receipts(receipts)
        except (OSError, StoreError, Error) as exc:
            raise CommandError(f'Email alert receipt import failed ({type(exc).__name__}).') from None
        self.stdout.write(f'Imported {inserted} receipts. {len(receipts) - inserted} already present.')
