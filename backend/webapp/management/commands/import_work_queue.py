# SPDX-License-Identifier: AGPL-3.0-only
"""Initialize PostgreSQL work queue storage from a private legacy snapshot."""
import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from psycopg import Error

from backend.match_orchestrator.store import StoreError
from backend.work_queue import jobs as J


class Command(BaseCommand):
    help = 'Initialize the migrated PostgreSQL work queue from existing private state.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path, nargs='?', help='Existing queue.json file')
        parser.add_argument('--empty', action='store_true', help='Initialize a new installation with no legacy queue')

    def handle(self, **options):
        source = options['source']
        dsn = os.environ.get(J.QUEUE_DATABASE)
        if not dsn:
            raise CommandError(f'Configure {J.QUEUE_DATABASE} for the migrated PostgreSQL database.')
        if bool(source) == options['empty']:
            raise CommandError('Choose an existing queue file or --empty.')
        if source and not source.is_file():
            raise CommandError('The existing queue file is required.')
        try:
            state = J.QueueStore(source).snapshot() if source else J._empty()
            created = J.PostgresQueueStore(dsn).initialize(state)
        except (OSError, StoreError, Error):
            raise CommandError('Work queue initialization failed. Check the source and target state.') from None
        self.stdout.write('Initialized the PostgreSQL work queue.' if created else 'The snapshot is already imported.')
