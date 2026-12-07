# SPDX-License-Identifier: AGPL-3.0-only
"""Publish committed dispute status notices that remain pending after a write."""
import json

from django.core.management.base import BaseCommand, CommandError

from backend.webapp import dispute_notices
from backend.webapp.models import PendingDisputeNotice


class Command(BaseCommand):
    help = 'Retry up to 100 pending dispute notices in event order.'

    def handle(self, **options):
        report = {'published': 0, 'pending': 0, 'skipped': 0}
        event_ids = list(PendingDisputeNotice.objects.order_by('pk').values_list('pk', flat=True)[:100])
        for event_id in event_ids:
            result = dispute_notices.publish(event_id)
            report[result] += 1
        self.stdout.write(json.dumps(report, sort_keys=True))
        if report['pending']:
            raise CommandError('Some dispute notices could not be published.')
