# SPDX-License-Identifier: AGPL-3.0-only
"""Finish permanent deletions that were interrupted or waiting for a worker. Safe to run repeatedly."""
import json

from django.core.management.base import BaseCommand

from backend.tournaments import tournaments as T
from backend.webapp import domain as D, tournament_deletion as X


class Command(BaseCommand):
    help = 'Remove the operational data of tournaments already deleted by an Admin.'

    def handle(self, **options):
        report = {'removed': 0, 'pending': 0, 'failed': 0}
        for tid, record in sorted(D.runtime().tournaments.store.snapshot()['tournaments'].items()):
            if record['status'] != T.DELETED or X.removed(tid):
                continue
            try:
                outcome = X.finish(tid, 'operator')
            except Exception as exc:  # one broken tournament must not stop the others; details stay out of output
                self.stderr.write(f'Tournament {tid} failed: {type(exc).__name__}')
                outcome = 'failed'
            report[outcome] += 1
        self.stdout.write(json.dumps(report, sort_keys=True))
        if report['failed']:
            raise SystemExit(1)
