# SPDX-License-Identifier: AGPL-3.0-only
"""Account directory and role replacement (BIO-406, CN-026/154; TC-07 AC-01..06, AC-11, AC-13)."""
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import DatabaseError, connection
from django.test import Client, TestCase, TransactionTestCase
from django.utils import timezone

from backend.tournaments import tournaments as T
from . import roles
from . import tests as fixtures
from .models import (
    AccountDeletion, AccountVerification, AuditEvent, Identity, OrganizerAssignment, TournamentAccess, UserAccess,
)

USERS = '/api/v1/users/'
PASSWORD = 'test-fixture-passphrase'


def browser(user):
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    client.csrf = client.get('/api/v1/auth/session/').json()['csrf']
    return client


def change(client, user, role, *, version=1, key='change', **overrides):
    body = {'roles': [role], 'expected_version': version, 'reason': 'Fixture staffing', 'confirm': True, **overrides}
    return client.generic('PUT', f'{USERS}{user.pk}/roles/', json.dumps(body), content_type='application/json',
                          headers={'X-CSRFToken': client.csrf, 'Idempotency-Key': key})


class RoleAdministration(TestCase):
    @classmethod
    def setUpTestData(cls):
        fixtures.FeatureAPI.setUpTestData.__func__(cls)

    def setUp(self):
        fixture = fixtures.FeatureAPI()
        fixture.a = self.a
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.rt = fixture.rt
        self.root_session = browser(self.admin)

    def summary(self, user):
        response = self.root_session.get(f'{USERS}{user.pk}/')
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def events(self):
        return AuditEvent.objects.filter(action='account_role_changed')

    def test_only_an_admin_reads_accounts_and_sees_the_documented_fields(self):
        listed = self.root_session.get(USERS)
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(listed['Cache-Control'], 'private, no-store')
        rows = {row['username']: row for row in listed.json()['items']}
        self.assertEqual({tuple(sorted(row)) for row in rows.values()}, {(
            'access_version', 'email', 'email_verified_at', 'id', 'roles', 'status', 'username')})
        self.assertEqual({name: rows[name]['roles'] for name in ('admin', 'organizer', 'captain-a', 'outsider')},
                         {'admin': ['ADMIN'], 'organizer': ['ORGANIZER'], 'captain-a': ['PARTICIPANT'],
                          'outsider': ['PARTICIPANT']})
        self.assertIsNone(rows['organizer']['email'])
        self.assertNotIn('pbkdf2', listed.content.decode())
        first = self.root_session.get(USERS + '?limit=2').json()
        self.assertEqual((len(first['items']), first['next_offset']), (2, 2))
        for query in ('?limit=0', '?limit=201', '?search=a', '?limit=1&limit=2'):
            self.assertEqual(self.root_session.get(USERS + query).status_code, 400, query)
        self.assertEqual(self.root_session.get('/api/v1/roles/').json(),
                         {'roles': ['ADMIN', 'ORGANIZER', 'PARTICIPANT']})
        self.assertEqual(self.root_session.get(USERS + '999999/').status_code, 404)
        for user in (self.org, self.a):
            other = browser(user)
            for target in (self.a.pk, 999999):
                self.assertEqual(other.get(f'{USERS}{target}/').status_code, 403)
                self.assertEqual(change(other, mock.Mock(pk=target), 'ADMIN').status_code, 403)
        self.assertEqual(Client().get(USERS).status_code, 401)

    def test_a_pending_suspended_or_deleted_account_is_described_as_such(self):
        AccountVerification.objects.create(user=self.a)
        get_user_model().objects.filter(pk=self.b.pk).update(is_active=False)
        AccountDeletion.objects.create(user=self.outsider, status=AccountDeletion.EXECUTED)
        self.assertEqual(self.summary(self.a)['status'], 'pending_verification')
        self.assertEqual(self.summary(self.b)['status'], 'suspended')
        deleted = self.summary(self.outsider)
        self.assertEqual((deleted['status'], deleted['roles']), ('deleted', []))
        AccountVerification.objects.filter(user=self.a).update(verified_at=timezone.now())
        self.assertEqual(self.summary(self.a)['status'], 'active')
        for user in (self.b, self.outsider):
            self.assertEqual(change(self.root_session, user, 'ORGANIZER', key=f'k{user.pk}').status_code, 409)
        self.assertFalse(self.events().exists())

    def test_a_grant_takes_effect_once_and_leaves_the_roster_alone(self):
        before = self.rt.registration.store.snapshot()
        member = browser(self.a)
        self.assertEqual(member.get('/api/v1/tournaments/cup/teams/ta/').status_code, 200)
        granted = change(self.root_session, self.a, 'ORGANIZER')
        self.assertEqual(granted.status_code, 200, granted.content)
        body = granted.json()
        self.assertEqual((body['roles'], body['access_version']), (['ORGANIZER'], 2))
        self.assertEqual(str(self.events().get().pk), body['audit_event_id'])
        self.assertEqual(change(self.root_session, self.a, 'ORGANIZER').json(), body)
        again = change(self.root_session, self.a, 'ORGANIZER', version=2, key='same')
        self.assertEqual((again.json()['access_version'], again.json()['audit_event_id']), (2, None))
        self.assertEqual(self.events().count(), 1)
        self.assertEqual(member.get('/api/v1/me/').json()['roles'], ['organizer'])
        self.assertEqual(member.get('/api/v1/me/').json()['access_version'], 2)
        self.assertEqual(member.get('/api/v1/tournaments/cup/teams/ta/').status_code, 404)
        self.assertEqual(self.rt.registration.store.snapshot(), before)

        back = change(self.root_session, self.a, 'PARTICIPANT', version=2, key='back')
        self.assertEqual(back.status_code, 200, back.content)
        self.assertEqual(member.get('/api/v1/tournaments/cup/teams/ta/').status_code, 200)

    def test_invalid_or_stale_requests_change_nothing(self):
        for index, overrides in enumerate((
                {'roles': []}, {'roles': ['OWNER']}, {'roles': ['ADMIN', 'ORGANIZER']},
                {'roles': ['ADMIN', 'ADMIN']}, {'roles': 'ADMIN'}, {'reason': ' '}, {'confirm': False},
                {'expected_version': 0}, {'expected_version': '1'}, {'granted_by': 'someone'})):
            response = change(self.root_session, self.a, 'ORGANIZER', key=f'bad-{index}', **overrides)
            self.assertEqual(response.status_code, 400, overrides)
        self.assertEqual(change(self.root_session, self.a, 'ORGANIZER', version=2, key='stale').status_code, 409)
        self.assertEqual(change(self.root_session, mock.Mock(pk=999999), 'ADMIN', key='nobody').status_code, 404)
        self.assertEqual(change(self.root_session, self.a, 'ORGANIZER', key='reused').status_code, 200)
        self.assertEqual(change(self.root_session, self.a, 'ADMIN', key='reused').status_code, 409)
        self.assertEqual(self.events().count(), 1)

    def test_removing_the_organizer_role_revokes_assignments_for_good(self):
        OrganizerAssignment.objects.create(user=self.org, tournament_id='second')
        session = browser(self.org)
        self.assertEqual(session.get('/api/v1/tournaments/cup/').status_code, 200)
        removed = change(self.root_session, self.org, 'PARTICIPANT')
        self.assertEqual(removed.status_code, 200, removed.content)
        self.assertFalse(OrganizerAssignment.objects.filter(user=self.org, active=True).exists())
        self.assertEqual(dict(TournamentAccess.objects.values_list('tournament_id', 'version')),
                         {'cup': 2, 'second': 2})
        self.assertEqual(AuditEvent.objects.filter(action='organizer_revoked').count(), 2)
        self.assertEqual(self.events().get().detail['revoked_assignments'], 2)
        self.assertEqual(session.get('/api/v1/tournaments/cup/').status_code, 404)
        restored = change(self.root_session, self.org, 'ORGANIZER', version=2, key='restore')
        self.assertEqual(restored.status_code, 200)
        self.assertFalse(OrganizerAssignment.objects.filter(user=self.org, active=True).exists())
        self.assertEqual(session.get('/api/v1/tournaments/cup/').status_code, 404)

    def test_the_last_active_admin_keeps_the_role(self):
        refused = change(self.root_session, self.admin, 'ORGANIZER')
        self.assertEqual(refused.status_code, 409, refused.content)
        self.assertEqual(change(self.root_session, self.a, 'ADMIN', key='second').status_code, 200)
        self.assertEqual(change(self.root_session, self.admin, 'PARTICIPANT', key='step-down').status_code, 200)
        self.assertEqual(self.root_session.get(USERS).status_code, 403)
        self.assertEqual(change(self.root_session, self.admin, 'PARTICIPANT', key='step-down').status_code, 403)
        self.assertEqual(browser(self.a).get(USERS).status_code, 200)

    def test_an_unfinished_deletion_blocks_a_role_change(self):
        AccountDeletion.objects.create(user=self.a)
        self.assertEqual(change(self.root_session, self.a, 'ORGANIZER').status_code, 409)
        self.assertFalse(self.events().exists())

    def test_a_failed_audit_write_rolls_the_change_back(self):
        real = AuditEvent.objects.create

        def fail(**values):
            if values['action'] == 'account_role_changed':
                raise DatabaseError('fixture audit failure')
            return real(**values)

        with mock.patch.object(roles.AuditEvent.objects, 'create', side_effect=fail):
            with self.assertRaises(DatabaseError):
                change(self.root_session, self.org, 'PARTICIPANT')
        self.assertEqual(Identity.objects.get(user=self.org).role, 'organizer')
        self.assertTrue(OrganizerAssignment.objects.filter(user=self.org, active=True).exists())
        self.assertFalse(UserAccess.objects.filter(user=self.org, version__gt=1).exists())
        self.assertFalse(AuditEvent.objects.filter(action='organizer_revoked').exists())
        self.assertEqual(change(self.root_session, self.org, 'PARTICIPANT').status_code, 200)
        self.assertEqual(self.events().count(), 1)


class RoleConcurrency(TransactionTestCase):
    def test_two_admins_stepping_down_at_once_leave_one(self):
        User = get_user_model()
        admins = [User.objects.create_superuser(name, password=PASSWORD) for name in ('first', 'second')]
        sessions = [browser(user) for user in admins]
        start = Barrier(2)

        def step_down(index):
            try:
                start.wait(10)
                return change(sessions[index], admins[index], 'PARTICIPANT', key=f'down-{index}').status_code
            finally:
                connection.close()

        with ThreadPoolExecutor(2) as pool:
            outcomes = sorted(pool.map(step_down, (0, 1)))
        self.assertEqual(outcomes, [200, 409])
        self.assertEqual(User.objects.filter(is_superuser=True, is_active=True).count(), 1)
