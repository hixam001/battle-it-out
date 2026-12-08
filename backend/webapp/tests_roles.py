# SPDX-License-Identifier: AGPL-3.0-only
"""Account directory and role replacement (BIO-406, CN-026/154; TC-07 AC-01..06, AC-11, AC-13)."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from threading import Barrier
from time import monotonic, sleep, time
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import DatabaseError, connection, transaction
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from backend.tournaments import tournaments as T
from . import domain as D, roles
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


def set_status(client, user, status, *, version=1, key='status', **overrides):
    body = {'status': status, 'expected_version': version, 'reason': 'Fixture staffing', 'confirm': True, **overrides}
    return client.generic('PUT', f'{USERS}{user.pk}/status/', json.dumps(body), content_type='application/json',
                          headers={'X-CSRFToken': client.csrf, 'Idempotency-Key': key})


class AccountSuspension(TestCase):
    """CN-220: an Admin stops and restores an account's access without changing what it holds."""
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
        return self.root_session.get(f'{USERS}{user.pk}/').json()

    def events(self):
        return list(AuditEvent.objects.filter(action__in=('account_suspended', 'account_reactivated'))
                    .order_by('pk').values_list('action', 'detail'))

    def test_suspension_ends_sessions_and_sign_in_and_reactivation_restores_the_same_access(self):
        for user in (self.org, self.a):
            with self.subTest(account=user.username):
                session = browser(user)
                before = session.get('/api/v1/me/').json()
                response = set_status(self.root_session, user, 'suspended', key=f'off-{user.pk}')
                self.assertEqual((response.status_code, response.json()['status'], response.json()['access_version']),
                                 (200, 'suspended', 2), response.content)
                self.assertEqual(session.get('/api/v1/me/').status_code, 401)
                self.assertFalse(Client().login(username=user.username, password=PASSWORD))
                self.assertEqual(self.summary(user)['status'], 'suspended')

                response = set_status(self.root_session, user, 'active', version=2, key=f'on-{user.pk}')
                self.assertEqual((response.status_code, response.json()['access_version']), (200, 3), response.content)
                self.assertEqual(session.get('/api/v1/me/').status_code, 401)  # the old cookie stays dead
                self.assertEqual(self.root_session.get('/api/v1/me/').status_code, 200)
                after = browser(user).get('/api/v1/me/').json()
                self.assertEqual(after, {**before, 'access_version': 3})
        self.assertEqual([action for action, _ in self.events()],
                         ['account_suspended', 'account_reactivated'] * 2)
        self.assertEqual(self.events()[0][1], {'user_id': str(self.org.pk), 'version': 2,
                                               'reason': 'Fixture staffing'})
        self.assertTrue(OrganizerAssignment.objects.filter(user=self.org, tournament_id='cup', active=True).exists())

    def test_retries_repeats_and_stale_revisions(self):
        first = set_status(self.root_session, self.org, 'suspended')
        self.assertEqual(set_status(self.root_session, self.org, 'suspended').json(), first.json())
        repeated = set_status(self.root_session, self.org, 'suspended', version=2, key='again')
        self.assertEqual((repeated.status_code, repeated.json()['audit_event_id']), (200, None))
        self.assertEqual(set_status(self.root_session, self.org, 'active', version=1, key='stale').status_code, 409)
        self.assertEqual(len(self.events()), 1)

    def test_refused_changes_alter_nothing(self):
        other = get_user_model().objects.create_user('waiting', password=PASSWORD, is_active=False)
        AccountVerification.objects.create(user=other)
        leaving = get_user_model().objects.create_user('leaving', password=PASSWORD)
        AccountDeletion.objects.create(user=leaving)
        for target, status, code in ((self.admin, 'suspended', 409), (other, 'active', 409),
                                     (leaving, 'suspended', 409)):
            with self.subTest(account=target.username):
                self.assertEqual(set_status(self.root_session, target, status,
                                            key=f'no-{target.pk}').status_code, code)
        for number, body in enumerate(({'confirm': False}, {'status': 'deleted'}, {'reason': ''})):
            with self.subTest(body=body):
                response = set_status(self.root_session, self.org, 'suspended', key=f'bad-{number}',
                                      **{k: v for k, v in body.items() if k != 'status'}) if 'status' not in body \
                    else set_status(self.root_session, self.org, body['status'], key=f'bad-{number}')
                self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(set_status(browser(self.org), self.a, 'suspended', key='organizer').status_code, 403)
        self.assertEqual(self.events(), [])
        self.assertTrue(get_user_model().objects.get(pk=self.admin.pk).is_active)

    def test_a_suspended_admin_does_not_count_as_the_remaining_admin(self):
        second = get_user_model().objects.create_superuser('second-admin', password=PASSWORD)
        self.assertEqual(set_status(self.root_session, second, 'suspended').status_code, 200)
        response = change(self.root_session, self.admin, 'ORGANIZER', key='demote-self')
        self.assertEqual(response.status_code, 409, response.content)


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

    def assert_waiting_for_writer(self, contender_pid):
        writer_pid = connection.connection.info.backend_pid
        deadline = monotonic() + 10
        while monotonic() < deadline:
            with connection.cursor() as cursor:
                cursor.execute('SELECT %s = ANY(pg_blocking_pids(%s))', [writer_pid, contender_pid])
                if cursor.fetchone()[0]:
                    return
            sleep(0.01)
        self.fail('The competing request did not wait for the open transaction.')

    def test_role_removal_and_assignment_serialize_in_both_orders(self):
        data = self.enterContext(TemporaryDirectory())
        self.enterContext(override_settings(BIO_DATA_DIR=Path(data)))
        users = get_user_model().objects
        role_admin = browser(users.create_superuser('role-admin', password=PASSWORD))
        assignment_admin = browser(users.create_superuser('assignment-admin', password=PASSWORD))
        tournaments = D.runtime().tournaments

        for first_write in ('grant', 'remove'):
            with self.subTest(first=first_write):
                target = users.create_user(f'organizer-{first_write}', password=PASSWORD)
                Identity.objects.create(user=target, role='organizer')
                same_session = browser(target)
                tid = f'cup-{first_write}'
                now = time()
                T.create(tournaments, fixtures.ADM, tid, 'Race fixture', '', now + 1000, now + 2000,
                         idempotency_key=tid)
                root = f'/api/v1/tournaments/{tid}/'
                pids = Queue()

                def grant():
                    return assignment_admin.post(
                        root + 'organizer-assignments/',
                        {'organizer_user_id': str(target.pk), 'expected_version': 1,
                         'confirm': True, 'reason': 'Fixture assignment'},
                        content_type='application/json', HTTP_X_CSRFTOKEN=assignment_admin.csrf,
                        HTTP_IDEMPOTENCY_KEY=f'assign-{tid}',
                    )

                def remove():
                    return change(role_admin, target, 'PARTICIPANT', key=f'remove-{tid}')

                def compete(action):
                    try:
                        connection.ensure_connection()
                        pids.put(connection.connection.info.backend_pid)
                        return action()
                    finally:
                        connection.close()

                first, second = (grant, remove) if first_write == 'grant' else (remove, grant)
                expected = (201, 200) if first_write == 'grant' else (200, 409)
                with ThreadPoolExecutor(1) as pool:
                    with transaction.atomic():
                        started = first()
                        self.assertEqual(started.status_code, expected[0], started.content)
                        pending = pool.submit(compete, second)
                        self.assert_waiting_for_writer(pids.get(timeout=10))
                    settled = pending.result(timeout=10)
                self.assertEqual(settled.status_code, expected[1], settled.content)
                self.assertEqual(same_session.get(root).status_code, 404)
                history = OrganizerAssignment.objects.filter(user=target, tournament_id=tid)
                events = AuditEvent.objects.filter(tournament_id=tid).order_by('id')
                if first_write == 'grant':
                    self.assertEqual(list(history.values_list('active', flat=True)), [False])
                    self.assertEqual(TournamentAccess.objects.get(pk=tid).version, 3)
                    self.assertEqual(list(events.values_list('action', flat=True)),
                                     ['organizer_assigned', 'organizer_revoked'])
                else:
                    self.assertFalse(history.exists())
                    self.assertFalse(TournamentAccess.objects.filter(pk=tid).exists())
                    self.assertFalse(events.exists())
                self.assertEqual(UserAccess.objects.get(user=target).version, 2)
                restored = change(role_admin, target, 'ORGANIZER', version=2, key=f'restore-{tid}')
                self.assertEqual(restored.status_code, 200, restored.content)
                self.assertFalse(history.filter(active=True).exists())
                self.assertEqual(same_session.get(root).status_code, 404)
