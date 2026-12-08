# SPDX-License-Identifier: AGPL-3.0-only
"""Anonymise sign-ups that were never verified and can no longer be. Safe to run repeatedly."""
import json

from django.core.management.base import BaseCommand

from backend.webapp import deletion


class Command(BaseCommand):
    help = 'Anonymise unverified participant accounts that can no longer be activated.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Count them and change nothing.')

    def handle(self, **options):
        report = {'expired': 0, 'kept': 0, 'failed': 0, 'dry_run': options['dry_run']}
        for pk in deletion.pending_accounts().order_by('user_id').values_list('user_id', flat=True):
            try:
                outcome = deletion.expire_pending_account(pk, dry_run=options['dry_run'])
            except Exception as exc:  # one broken account must not stop the others; details stay out of output
                self.stderr.write(f'Account {pk} failed: {type(exc).__name__}')
                outcome = 'failed'
            report[outcome] += 1
        self.stdout.write(json.dumps(report, sort_keys=True))
        if report['failed']:
            raise SystemExit(1)
