# SPDX-License-Identifier: AGPL-3.0-only
"""Operator fallback while no email sender is configured: issue a verification token for a pending account."""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from backend.webapp import accounts
from backend.webapp.models import AccountVerification, AuditEvent


class Command(BaseCommand):
    help = 'Print a verification link for a pending account. Send it only to that official email address.'

    def add_arguments(self, parser):
        parser.add_argument('email')
        parser.add_argument('--reason', required=True)

    def handle(self, **options):
        reason = options['reason'].strip()
        if not reason or len(reason) > 500:
            raise CommandError('A reason of 1–500 characters is required')
        with transaction.atomic():
            user = get_user_model().objects.select_for_update().filter(
                username=options['email'].strip().lower()).first()
            if user is None or not AccountVerification.objects.filter(user=user, verified_at=None).exists():
                raise CommandError('No account is waiting to verify this email')
            token = accounts.verification_token(user)
            AuditEvent.objects.create(actor_id_text='operator', tournament_id='', action='verification_link_issued',
                                      detail={'user_id': str(user.pk), 'reason': reason})
        self.stdout.write(f'/verify-email#token={token}')
