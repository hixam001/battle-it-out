# SPDX-License-Identifier: AGPL-3.0-only
"""Deleting and restoring an archived tournament's team over HTTP (BIO-609, SRD-068, FLOW-08)."""
import json

from django.test import Client, TestCase

from backend.registration import registration as G
from backend.tournaments import tournaments as T
from . import tests as fixtures
from .models import OrganizerAssignment

CUP = '/api/v1/tournaments/cup/'
TEAM = CUP + 'teams/ta/'
BODY = {'confirm': True, 'reason': 'The team withdrew its profile.'}


class ArchivedTeamAPI(TestCase):
    @classmethod
    def setUpTestData(cls):
        fixtures.FeatureAPI.setUpTestData.__func__(cls)

    def setUp(self):
        fixture = fixtures.FeatureAPI()
        fixture.a = self.a
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.rt = fixture.rt
        self.sid = next(item['id'] for item in self.rt.flow.registry.store.snapshot()['submissions'].values()
                        if item['team_id'] == 'ta')

    def archive(self):
        with self.rt.tournaments.store.transaction() as state:
            state['tournaments']['cup']['status'] = T.ARCHIVED

    def session(self, user):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(user)
        return browser, browser.get('/api/v1/auth/session/').json()['csrf']

    def change(self, session, method, path, body=BODY):
        browser, token = session
        return browser.generic(method, path, json.dumps(body), content_type='application/json',
                               HTTP_X_CSRFTOKEN=token)

    def private_paths(self):
        return [TEAM, TEAM + 'submissions/', f'{CUP}submissions/{self.sid}/download/',
                f'{CUP}submissions/{self.sid}/validation/']

    def test_delete_removes_member_access_and_keeps_results_until_an_admin_restores(self):
        self.archive()
        member, _ = self.session(self.a)
        organizer = self.session(self.org)
        admin = self.session(self.admin)
        for path in self.private_paths():
            self.assertEqual(member.get(path).status_code, 200, path)
        bracket = member.get(CUP + 'bracket/').json()

        response = self.change(organizer, 'DELETE', TEAM)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response['Cache-Control'], 'private, no-store')
        self.assertEqual(response.json()['status'], 'deleted')
        for path in self.private_paths():
            self.assertEqual(member.get(path).status_code, 404, path)
        self.assertEqual(member.get('/api/v1/me/').json()['memberships'], [])
        self.assertEqual(member.get(CUP + 'bracket/').json(), bracket)
        self.assertEqual(self.session(self.b)[0].get(CUP + 'teams/tb/').status_code, 200)

        staff_view = organizer[0].get(TEAM).json()
        self.assertEqual(staff_view['deleted_at'], response.json()['deleted_at'])
        self.assertEqual(organizer[0].get(CUP + 'roster/report/').json()['deleted_teams'], ['ta'])
        self.assertEqual(organizer[0].get(f'{CUP}submissions/{self.sid}/download/').status_code, 200)

        self.assertEqual(self.change(organizer, 'POST', TEAM + 'restore/').status_code, 403)
        restored = self.change(admin, 'POST', TEAM + 'restore/')
        self.assertEqual(restored.status_code, 200, restored.content)
        self.assertEqual(restored.json()['status'], 'active')
        for path in self.private_paths():
            self.assertEqual(member.get(path).status_code, 200, path)
        audit = admin[0].get(CUP + 'audit-logs/?limit=200').json()['items']
        self.assertEqual({'team_delete', 'team_restore'},
                         {item['action'] for item in audit if item['action'].startswith('team_')})

    def test_requests_need_an_archive_current_scope_confirmation_and_a_reason(self):
        organizer = self.session(self.org)
        early = self.change(organizer, 'DELETE', TEAM)
        self.assertEqual(early.status_code, 409, early.content)
        self.archive()
        for body in ({'confirm': False, 'reason': 'x'}, {'confirm': True, 'reason': ' '},
                     {'confirm': True}, {**BODY, 'extra': 1}):
            self.assertEqual(self.change(organizer, 'DELETE', TEAM, body).status_code, 400, body)
        self.assertEqual(self.change(organizer, 'DELETE', CUP + 'teams/nobody/').status_code, 404)
        self.assertEqual(self.change(self.session(self.a), 'DELETE', TEAM).status_code, 403)
        OrganizerAssignment.objects.filter(user=self.org).update(active=False)
        self.assertEqual(self.change(organizer, 'DELETE', TEAM).status_code, 404)
        self.assertEqual(G.deleted_teams(self.rt.registration, 'cup'), {})

    def test_a_permanently_deleted_tournament_offers_no_restore(self):
        self.archive()
        admin = self.session(self.admin)
        self.assertEqual(self.change(admin, 'DELETE', TEAM).status_code, 200)
        with self.rt.tournaments.store.transaction() as state:
            state['tournaments']['cup']['status'] = T.DELETED
        self.assertEqual(self.change(admin, 'POST', TEAM + 'restore/').status_code, 404)
