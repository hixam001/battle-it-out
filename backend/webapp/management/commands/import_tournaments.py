# SPDX-License-Identifier: AGPL-3.0-only
"""Initialize PostgreSQL tournament storage from a private legacy snapshot."""
import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from psycopg import Error

from backend.match_orchestrator.store import StoreError
from backend.tournaments import tournaments as T


class Command(BaseCommand):
    help = 'Initialize migrated PostgreSQL tournament storage from existing private state.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path, nargs='?', help='Existing tournaments.json file')
        parser.add_argument('--empty', action='store_true', help='Initialize a new installation with no tournaments')

    def handle(self, **options):
        source = options['source']
        dsn = os.environ.get(T.TOURNAMENT_DATABASE)
        if not dsn:
            raise CommandError(f'Configure {T.TOURNAMENT_DATABASE} for the migrated PostgreSQL database.')
        if bool(source) == options['empty']:
            raise CommandError('Choose an existing tournament file or --empty.')
        if source and not source.is_file():
            raise CommandError('The existing tournament file is required.')
        try:
            state = T.TournamentStore(source).snapshot() if source else T._empty_state()
            created = T.PostgresTournamentStore(dsn).initialize(state)
        except (OSError, StoreError, Error):
            raise CommandError('Tournament storage initialization failed. Check the source and target state.') from None
        self.stdout.write('Initialized PostgreSQL tournament storage.' if created else 'The snapshot is already imported.')
