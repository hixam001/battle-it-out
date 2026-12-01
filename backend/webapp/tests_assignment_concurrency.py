# SPDX-License-Identifier: AGPL-3.0-only
"""Organizer assignment writes serialize on the PostgreSQL revision row."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.test import TransactionTestCase

from . import assignment_store as A
from .models import AuditEvent, OrganizerAssignment, TournamentAccess


class OrganizerAssignmentConcurrency(TransactionTestCase):
    def test_an_overlapping_write_with_the_same_revision_conflicts(self):
        first, second = (get_user_model().objects.create_user(name) for name in ('first', 'second'))
        TournamentAccess.objects.create(tournament_id='cup')
        first_holds_revision, second_read_revision = Event(), Event()

        def grant(user, before, after):
            try:
                if before:
                    self.assertTrue(before.wait(10))
                with transaction.atomic():
                    revision = A.lock_revision('cup', 1)
                    after.set()
                    if not before:
                        # Stay uncommitted long enough for an unlocked reader to see the old revision.
                        second_read_revision.wait(1)
                    A.assign(revision, user, 'operator', 'Concurrent grant')
                return 'committed'
            except A.RevisionConflict:
                return 'conflict'
            finally:
                connection.close()

        with ThreadPoolExecutor(2) as pool:
            holder = pool.submit(grant, first, None, first_holds_revision)
            contender = pool.submit(grant, second, first_holds_revision, second_read_revision)
            outcomes = holder.result(timeout=20), contender.result(timeout=20)
        self.assertEqual(outcomes, ('committed', 'conflict'))
        self.assertEqual(TournamentAccess.objects.get(pk='cup').version, 2)
        self.assertEqual(list(OrganizerAssignment.objects.values_list('user_id', flat=True)), [first.pk])
        self.assertEqual(AuditEvent.objects.count(), 1)
