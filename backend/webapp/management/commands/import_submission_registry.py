# SPDX-License-Identifier: AGPL-3.0-only
"""Initialize PostgreSQL submission metadata from a private legacy snapshot."""
import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from psycopg import Error

from backend.match_orchestrator.store import StoreError
from backend.submission_registry import registry as R


class Command(BaseCommand):
    help = 'Initialize PostgreSQL submission metadata from an existing private registry.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path, nargs='?', help='Existing registry.json file')
        parser.add_argument('--empty', action='store_true', help='Initialize new storage with no submissions')

    def handle(self, **options):
        source = options['source']
        dsn = os.environ.get(R.REGISTRY_DATABASE)
        if not dsn:
            raise CommandError(f'Configure {R.REGISTRY_DATABASE} for the migrated PostgreSQL database.')
        if bool(source) == options['empty']:
            raise CommandError('Choose an existing registry file or --empty.')
        if source and not source.is_file():
            raise CommandError('The existing registry file is required.')
        try:
            state = R.RegistryStore(source).snapshot() if source else R._empty_state()
            created = R.PostgresRegistryStore(dsn).initialize(state)
        except (OSError, StoreError, Error):
            raise CommandError('Submission registry initialization failed. Check the source and target state.') from None
        self.stdout.write('Initialized PostgreSQL submission metadata.' if created else 'The snapshot is already imported.')
