# SPDX-License-Identifier: AGPL-3.0-only
"""Initialize PostgreSQL match storage from a private legacy snapshot."""
import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from psycopg import Error

from backend.match_orchestrator import match_store as M
from backend.match_orchestrator.store import JsonFileStore, StoreError, empty_state


class Command(BaseCommand):
    help = 'Initialize PostgreSQL match and bracket metadata from an existing private snapshot.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path, nargs='?', help='Existing matches.json file')
        parser.add_argument('--empty', action='store_true', help='Initialize new storage with no matches')

    def handle(self, **options):
        source = options['source']
        dsn = os.environ.get(M.MATCH_DATABASE)
        if not dsn:
            raise CommandError(f'Configure {M.MATCH_DATABASE} for the migrated PostgreSQL database.')
        if bool(source) == options['empty']:
            raise CommandError('Choose an existing match store file or --empty.')
        if source and not source.is_file():
            raise CommandError('The existing match store is required.')
        try:
            state = JsonFileStore(source).snapshot() if source else empty_state()
            created = M.PostgresMatchStore(dsn).initialize(state)
        except (OSError, StoreError, Error):
            raise CommandError('Match store initialization failed. Check the source and target state.') from None
        self.stdout.write('Initialized PostgreSQL match storage.' if created else 'The snapshot is already imported.')
