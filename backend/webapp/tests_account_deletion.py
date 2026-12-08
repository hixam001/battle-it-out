# SPDX-License-Identifier: AGPL-3.0-only
"""Participant account deletion over HTTP and the executing command (BIO-608, SRD-065..067, FLOW-07)."""
import io
import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import Client, TestCase

from backend.notifications import notifications as N
from backend.registration import registration as G
from backend.tournaments import tournaments as T
from . import tests as fixtures
from .models import AccountDeletion, AuditEvent, Identity

URL = '/api/v1/me/deletion-request/'
PASSWORD = 'test-fixture-passphrase'


class AccountDeletionAPI(TestCase):
    @classmethod
    def setUpTestData(cls):
        fixtures.FeatureAPI.setUpTestData.__func__(cls)
        cls.mate = get_user_model().objects.create_user('mate', email='m@uni.edu', password=PASSWORD)
        Identity.objects.create(user=cls.mate, role='participant', roster_user_id='roster-m')

    def setUp(self):
        fixture = fixtures.FeatureAPI()
        fixture.a = self.a
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.rt, clock = fixture.rt, fixture.clock
        # A second verified member of team `ta`, so its captain has a successor.
        with self.rt.tournaments.store.transaction() as state:
            state['tournaments']['cup']['deadlines'][T.REGISTRATION] = fixture.now + 60
        G.import_roster(self.rt.registration, fixtures.ADM, 'cup', [
            {'email': 'm@uni.edu', 'team_key': 'ta', 'team_name': 'TA', 'member_number': 2, 'role': 'member'}])
        entry = next(e for e in G.list_roster(self.rt.registration, fixtures.ADM, 'cup') if e['email'] == 'm@uni.edu')
        code = G.issue_codes(self.rt.registration, fixtures.ADM, 'cup', [entry['id']])['issued'][0]['code']
        G.claim(self.rt.registration, 'cup', 'm@uni.edu', code, 'roster-m')
        G.confirm_email(self.rt.registration, 'cup', 'roster-m')
        N.notify(self.rt.notifications, 'announcement', 'cup', ['roster-a', 'roster-b'],
                 {'headline': 'Private', 'message': 'Fixture.'}, event_key='deletion')

    def status(self, value):
        with self.rt.tournaments.store.transaction() as state:
            state['tournaments']['cup']['status'] = value

    def session(self, user):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(user)
        return browser

    def send(self, browser, method, body=None):
        token = browser.get('/api/v1/auth/session/').json()['csrf']
        return browser.generic(method, URL, json.dumps(body or {}), content_type='application/json',
                               HTTP_X_CSRFTOKEN=token)

    def ask(self, browser):
        response = self.send(browser, 'POST', {'confirm': True, 'password': PASSWORD})
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def process(self):
        output = io.StringIO()
        call_command('process_account_deletions', stdout=output, stderr=io.StringIO())
        return json.loads(output.getvalue())

    def test_a_request_waits_while_the_team_competes_and_can_be_cancelled(self):
        browser = self.session(self.mate)
        self.assertEqual(browser.get(URL).json(), {'status': 'none'})
        first = self.ask(browser)
        self.assertEqual((first['status'], first['competing_tournaments'], first['can_cancel']),
                         ('queued', ['cup'], True))
        self.assertEqual(self.ask(browser), first)
        self.assertEqual(self.process()['queued'], 1)
        self.assertEqual(self.send(browser, 'DELETE').json(), {'status': 'cancelled'})
        self.assertEqual(browser.get(URL).json(), {'status': 'none'})
        self.assertEqual(self.send(browser, 'DELETE').status_code, 409)
        self.assertEqual(self.ask(browser)['status'], 'queued')
        self.assertEqual(AccountDeletion.objects.filter(user=self.mate).count(), 2)
        self.assertEqual(len(G.memberships(self.rt.registration, 'roster-m')), 1)

    def test_execution_removes_the_person_passes_the_captaincy_and_keeps_results(self):
        browser = self.session(self.a)
        self.status(T.COMPLETED)
        matches = self.rt.flow.store.snapshot()
        other_feed = self.rt.notifications.store.snapshot()['inbox']['roster-b']
        self.assertEqual(self.ask(browser)['status'], 'scheduled')
        self.assertEqual(self.process(), {'executed': 1, 'queued': 0, 'skipped': 0, 'failed': 0})
        self.assertEqual(G.memberships(self.rt.registration, 'roster-a'), [])
        self.assertEqual(G.actor_for(self.rt.registration, 'roster-m').captain_of, frozenset({'ta'}))
        self.assertNotIn('a@uni.edu', json.dumps(self.rt.registration.store.snapshot()))
        notices = self.rt.notifications.store.snapshot()
        self.assertNotIn('roster-a', notices['inbox'])
        self.assertEqual(notices['inbox']['roster-b'], other_feed)
        self.assertEqual(self.rt.flow.store.snapshot(), matches)
        user = get_user_model().objects.get(pk=self.a.pk)
        self.assertEqual((user.username, user.email, user.is_active, user.has_usable_password()),
                         (f'deleted-account-{user.pk}', '', False, False))
        self.assertFalse(Identity.objects.filter(user=user).exists())
        self.assertEqual(browser.get(URL).status_code, 401)
        login = Client().post('/api/v1/auth/login/', json.dumps({'username': 'captain-a', 'password': PASSWORD}),
                              content_type='application/json')
        self.assertEqual(login.status_code, 401)
        self.assertEqual(AuditEvent.objects.filter(action='account_deleted').get().detail, {'user_id': str(user.pk)})
        self.assertEqual(self.process()['executed'], 0)

    def test_a_captain_without_a_successor_is_deleted_and_the_team_left_inactive(self):
        self.status(T.COMPLETED)
        matches = self.rt.flow.store.snapshot()
        view = self.ask(self.session(self.b))
        self.assertEqual((view['status'], view['teams_left_without_captain']),
                         ('scheduled', [{'tournament_id': 'cup', 'team_id': 'tb'}]))
        self.assertEqual(self.process()['executed'], 1)
        self.assertFalse(get_user_model().objects.get(pk=self.b.pk).is_active)
        admin = self.session(self.admin)
        report = admin.get('/api/v1/tournaments/cup/roster/report/').json()
        self.assertEqual(report['inactive_teams'], ['tb'])
        team = admin.get('/api/v1/tournaments/cup/teams/tb/').json()
        self.assertEqual((team['members'], 'inactive_since' in team), ([], True))
        self.assertEqual(self.session(self.a).get('/api/v1/tournaments/cup/teams/tb/').status_code, 404)
        self.assertEqual(self.rt.flow.store.snapshot(), matches)

    def test_an_eliminated_team_member_does_not_wait_for_the_tournament(self):
        self.status(T.RUNNING)
        series = next(iter(self.rt.flow.store.snapshot()['series'].values()))
        loser = series['result']['loser_team']
        out, still_in = (self.mate, self.b) if loser == 'ta' else (self.b, self.mate)
        self.assertEqual(self.ask(self.session(out))['status'], 'scheduled')
        self.assertEqual(self.ask(self.session(still_in))['status'], 'queued')

    def test_an_interrupted_execution_cannot_be_cancelled_and_completes_on_the_next_run(self):
        self.status(T.COMPLETED)
        browser = self.session(self.mate)
        self.ask(browser)
        with mock.patch.object(N, 'forget_recipient', side_effect=RuntimeError('fixture stop')):
            with self.assertRaises(SystemExit):
                self.process()
        self.assertEqual(AccountDeletion.objects.get().status, 'executing')
        self.assertTrue(get_user_model().objects.get(pk=self.mate.pk).is_active)
        self.assertEqual(browser.get(URL).json()['can_cancel'], False)
        self.assertEqual(self.send(browser, 'DELETE').status_code, 409)
        self.assertEqual(self.process()['executed'], 1)
        self.assertEqual(AccountDeletion.objects.get().status, 'executed')

    def test_an_account_with_no_roster_place_is_scheduled_at_once(self):
        self.assertEqual(self.ask(self.session(self.outsider))['status'], 'scheduled')
        self.assertEqual(self.process()['executed'], 1)

    def test_operations_shows_what_each_unfinished_request_waits_for(self):
        admin = self.session(self.admin)

        def summary():
            response = admin.get('/api/v1/admin/operations/')
            self.assertEqual(response.status_code, 200, response.content)
            return response.json()['account_deletions']

        self.assertEqual(summary(), {'scheduled': 0, 'queued': 0, 'executing': 0, 'truncated': False})
        self.ask(self.session(self.mate))
        self.assertEqual(summary()['queued'], 1)
        self.status(T.COMPLETED)
        self.ask(self.session(self.b))
        current = summary()
        self.assertEqual((current['scheduled'], current['queued']), (2, 0))
        self.assertNotIn('b@uni.edu', json.dumps(current))
        AccountDeletion.objects.filter(user=self.mate).update(status=AccountDeletion.EXECUTING)
        self.assertEqual(summary()['executing'], 1)
        with mock.patch('backend.webapp.deletion.OPERATIONS_LIMIT', 1):
            self.assertTrue(summary()['truncated'])

    def test_an_operator_reapplies_a_deletion_lost_by_a_restore(self):
        self.status(T.COMPLETED)

        def reapply(user_id, reason='Deleted after the restored snapshot'):
            output = io.StringIO()
            call_command('reapply_account_deletion', str(user_id), reason=reason, stdout=output)
            return output.getvalue()

        for user_id, reason in ((self.admin.pk, 'x'), (self.org.pk, 'x'), (999999, 'x'), (self.mate.pk, ' ')):
            with self.assertRaises(CommandError):
                reapply(user_id, reason)
        self.assertIn('Queued', reapply(self.mate.pk))
        self.assertIn('already unfinished', reapply(self.mate.pk))
        self.assertEqual(AccountDeletion.objects.count(), 1)
        self.assertEqual(AuditEvent.objects.get(action='account_deletion_reapplied').detail,
                         {'user_id': str(self.mate.pk), 'reason': 'Deleted after the restored snapshot'})
        self.assertEqual(self.process()['executed'], 1)

    def test_staff_and_unconfirmed_requests_are_refused(self):
        for user in (self.admin, self.org):
            browser = self.session(user)
            self.assertEqual(browser.get(URL).status_code, 403)
            self.assertEqual(self.send(browser, 'POST', {'confirm': True, 'password': PASSWORD}).status_code, 403)
        for body in ({}, {'confirm': False, 'password': PASSWORD}, {'confirm': 'yes', 'password': PASSWORD},
                     {'confirm': True}, {'confirm': True, 'password': 'wrong-fixture'},
                     {'confirm': True, 'password': PASSWORD, 'user_id': 1}):
            self.assertEqual(self.send(self.session(self.mate), 'POST', body).status_code, 400, body)
        self.assertFalse(AccountDeletion.objects.exists())
