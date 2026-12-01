# SPDX-License-Identifier: AGPL-3.0-only
"""Execute every account deletion request that nothing blocks. Safe to run repeatedly."""
import json

from django.core.management.base import BaseCommand

from backend.webapp import deletion
from backend.webapp.models import AccountDeletion


class Command(BaseCommand):
    help = 'Execute eligible participant account deletion requests.'

    def handle(self, **options):
        report = {'executed': 0, 'queued': 0, 'held': 0, 'skipped': 0, 'failed': 0}
        held = []
        for pk, user_id in AccountDeletion.objects.filter(status__in=deletion.UNFINISHED).order_by('pk') \
                .values_list('pk', 'user_id'):
            try:
                outcome = deletion.execute(pk)
            except Exception as exc:  # one broken request must not stop the others; details stay out of output
                self.stderr.write(f'Request {pk} failed: {type(exc).__name__}')
                outcome = 'failed'
            report[outcome] += 1
            if outcome == 'held':
                held.append(user_id)
        self.stdout.write(json.dumps({**report, 'held_user_ids': held}, sort_keys=True))
        if report['failed']:
            raise SystemExit(1)
