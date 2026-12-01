# SPDX-License-Identifier: AGPL-3.0-only
"""Operator fallback while no email sender is configured: issue a password reset token for a participant."""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from backend.registration import registration as G
from backend.webapp import recovery
from backend.webapp.models import AuditEvent


class Command(BaseCommand):
    help = 'Print a password reset link for a participant. Send it only to that official email address.'

    def add_arguments(self, parser):
        parser.add_argument('email')
        parser.add_argument('--reason', required=True)

    def handle(self, **options):
        reason = options['reason'].strip()
        if not reason or len(reason) > 500:
            raise CommandError('A reason of 1–500 characters is required')
        try:
            email = G.normalize_email(options['email'])
        except G.Invalid:
            raise CommandError('Enter a valid email address') from None
        with transaction.atomic():
            user = recovery.account_for(email)
            if user is None:
                raise CommandError('No participant account can reset a password for this email')
            token = recovery.reset_token(user)
            AuditEvent.objects.create(actor_id_text='operator', tournament_id='', action='password_reset_link_issued',
                                      detail={'user_id': str(user.pk), 'reason': reason})
        self.stdout.write(f'/reset-password#token={token}')
