# SPDX-License-Identifier: AGPL-3.0-only
"""Initialize PostgreSQL registration storage from a private legacy snapshot."""
import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from psycopg import Error

from backend.match_orchestrator.store import StoreError
from backend.registration import registration as G


class Command(BaseCommand):
    help = 'Initialize the migrated PostgreSQL registration from existing private state.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path, nargs='?', help='Existing registration.json file')
        parser.add_argument('--empty', action='store_true', help='Initialize a new installation with no legacy roster')

    def handle(self, **options):
        source = options['source']
        dsn = os.environ.get(G.REGISTRATION_DATABASE)
        if not dsn:
            raise CommandError(f'Configure {G.REGISTRATION_DATABASE} for the migrated PostgreSQL database.')
        if bool(source) == options['empty']:
            raise CommandError('Choose an existing registration file or --empty.')
        if source and not source.is_file():
            raise CommandError('The existing registration file is required.')
        try:
            state = G.RosterStore(source).snapshot() if source else G._empty_state()
            created = G.PostgresRosterStore(dsn).initialize(state)
        except (OSError, StoreError, Error):
            raise CommandError('Registration initialization failed. Check the source and target state.') from None
        self.stdout.write('Initialized PostgreSQL registration storage.' if created else 'The snapshot is already imported.')
