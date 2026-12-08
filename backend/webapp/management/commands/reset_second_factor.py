# SPDX-License-Identifier: AGPL-3.0-only
"""Remove a staff account's authenticator secret after the phone and backup codes are lost (CN-230)."""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from backend.webapp.models import AuditEvent, SecondFactor
from backend.webapp.roles import end_sessions


class Command(BaseCommand):
    help = "Remove one account's authenticator secret and sign it out. Check who is asking first."

    def add_arguments(self, parser):
        parser.add_argument('username')

    def handle(self, **options):
        user = get_user_model().objects.filter(username=options['username']).first()
        if user is None:
            raise CommandError('No such account.')
        with transaction.atomic():
            removed, _ = SecondFactor.objects.filter(user=user).delete()
            if not removed:
                raise CommandError('That account has no authenticator set up.')
            end_sessions(user)
            AuditEvent.objects.create(actor_id_text='operator', tournament_id='', action='second_factor_reset',
                                      detail={'user_id': str(user.pk)})
        self.stdout.write('Removed. The account sets up a new authenticator at its next sign-in.')
