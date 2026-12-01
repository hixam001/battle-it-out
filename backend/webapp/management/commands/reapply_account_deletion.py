# SPDX-License-Identifier: AGPL-3.0-only
"""Operator reconciliation after a restore: queue again a deletion that a newer system had already carried out."""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from rest_framework.exceptions import PermissionDenied

from backend.webapp import deletion
from backend.webapp.models import AccountDeletion, AuditEvent


class Command(BaseCommand):
    help = ('Queue the deletion of an account that was already deleted before a restore. '
            'The normal checks still apply when process_account_deletions runs.')

    def add_arguments(self, parser):
        parser.add_argument('user_id', type=int)
        parser.add_argument('--reason', required=True)

    def handle(self, **options):
        reason = options['reason'].strip()
        if not reason or len(reason) > 500:
            raise CommandError('A reason of 1–500 characters is required')
        with transaction.atomic():
            user = get_user_model().objects.select_for_update().filter(pk=options['user_id']).first()
            if user is None:
                raise CommandError('No such account')
            try:
                deletion.require_participant(user)
            except PermissionDenied:
                raise CommandError('Only participant accounts can be deleted') from None
            if AccountDeletion.objects.filter(user=user, status__in=deletion.UNFINISHED).exists():
                self.stdout.write('A deletion request is already unfinished for this account.')
                return
            AccountDeletion.objects.create(user=user)
            AuditEvent.objects.create(actor_id_text='operator', tournament_id='', action='account_deletion_reapplied',
                                      detail={'user_id': str(user.pk), 'reason': reason})
        self.stdout.write('Queued. Run process_account_deletions to carry it out.')
