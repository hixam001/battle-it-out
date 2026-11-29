# SPDX-License-Identifier: AGPL-3.0-only
"""Initialize PostgreSQL notification storage from a private legacy snapshot."""
import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from psycopg import Error

from backend.match_orchestrator.store import StoreError
from backend.notifications.store import NOTIFICATION_DATABASE, NotificationStore, PostgresNotificationStore, empty_state


class Command(BaseCommand):
    help = 'Initialize the migrated PostgreSQL notification store from existing private state.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path, nargs='?', help='Existing notifications.json file')
        parser.add_argument('--empty', action='store_true', help='Initialize a new installation with no legacy notices')

    def handle(self, **options):
        source = options['source']
        dsn = os.environ.get(NOTIFICATION_DATABASE)
        if not dsn:
            raise CommandError(f'Configure {NOTIFICATION_DATABASE} for the migrated PostgreSQL database.')
        if bool(source) == options['empty']:
            raise CommandError('Choose an existing notification file or --empty.')
        if source and not source.is_file():
            raise CommandError('The existing notification file is required.')
        try:
            state = NotificationStore(source).snapshot() if source else empty_state()
            created = PostgresNotificationStore(dsn).initialize(state)
        except (OSError, StoreError, Error):
            raise CommandError('Notification store initialization failed. Check the source and target state.') from None
        self.stdout.write('Initialized PostgreSQL notification storage.' if created else 'The snapshot is already imported.')
