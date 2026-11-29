# SPDX-License-Identifier: AGPL-3.0-only
"""Initialize PostgreSQL replay indexing from a private legacy snapshot."""
import os
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from psycopg import Error

from backend.match_orchestrator import replays as P
from backend.match_orchestrator.store import StoreError


class Command(BaseCommand):
    help = 'Initialize PostgreSQL replay indexing from an existing private index.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path, nargs='?', help='Existing replays.json file')
        parser.add_argument('--empty', action='store_true', help='Initialize new storage with no replay records')

    def handle(self, **options):
        source = options['source']
        dsn = os.environ.get(P.REPLAY_INDEX_DATABASE)
        if not dsn:
            raise CommandError(f'Configure {P.REPLAY_INDEX_DATABASE} for the migrated PostgreSQL database.')
        if bool(source) == options['empty']:
            raise CommandError('Choose an existing replay index file or --empty.')
        if source and not source.is_file():
            raise CommandError('The existing replay index file is required.')
        try:
            state = P.ReplayIndex(source).snapshot() if source else P._empty_index()
            target = P.PostgresReplayIndex(dsn, settings.BIO_DATA_DIR / 'replays.json')
            created = target.initialize(state)
        except (OSError, StoreError, Error):
            raise CommandError('Replay index initialization failed. Check the source and target state.') from None
        self.stdout.write('Initialized the PostgreSQL replay index.' if created else 'The snapshot is already imported.')
