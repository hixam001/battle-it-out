# SPDX-License-Identifier: AGPL-3.0-only
"""The qualification draw over HTTP with real sessions (BIO-303, CN-173)."""
import json
import os
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase
from psycopg.conninfo import make_conninfo

from backend.match_orchestrator import maps as M
from backend.notifications import notifications as N, sources as NS
from backend.notifications.store import NOTIFICATION_DATABASE
from backend.registration.registration import REGISTRATION_DATABASE
from backend.tournaments import tournaments as T
from . import tests as fixtures
from . import tests_roles
from .models import OrganizerAssignment

TID = 'qualify'
DRAW = f'/api/v1/tournaments/{TID}/qualification-draw/'
BODY = {'teams': ['qa', 'qb'], 'slots': 1, 'confirm': True}


class QualificationAPI(TransactionTestCase):
    def setUp(self):
        fixtures.FeatureAPI.setUpTestData.__func__(self)
        OrganizerAssignment.objects.create(user=self.org, tournament_id=TID)
        database = connection.settings_dict
        dsn = make_conninfo(dbname=database['NAME'], user=database['USER'], password=database['PASSWORD'],
                            host=database['HOST'], port=database['PORT'], options='-c lock_timeout=10000')
        self.enterContext(mock.patch.dict(os.environ, dict.fromkeys(
            (T.TOURNAMENT_DATABASE, REGISTRATION_DATABASE, NOTIFICATION_DATABASE), dsn)))
        for command in ('import_tournaments', 'import_registration', 'import_notifications'):
            call_command(command, '--empty', stdout=StringIO())
        fixture = fixtures.FeatureAPI()
        fixture.a = self.a
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.rt = fixture.rt
        fixture.make_cup(TID, fixture.now + 2000, fixture.now + 3000)
        fixture.register(TID, [('a', 'qa'), ('b', 'qb'), ('c', 'qc')])

    def draw(self, client, body=BODY):
        return client.generic('POST', DRAW, json.dumps(body), content_type='application/json',
                              headers={'X-CSRFToken': client.csrf})

    def test_staff_draw_once_and_members_see_the_result(self):
        organizer = tests_roles.browser(self.org)
        member = tests_roles.browser(self.a)
        self.assertEqual(member.get(DRAW).json(), {'draw': None})
        made = self.draw(organizer)
        self.assertEqual(made.status_code, 200, made.content)
        draw = made.json()['draw']
        self.assertEqual((draw['teams'], draw['slots'], draw['drawn_by']), (['qa', 'qb'], 1, str(self.org.pk)))
        self.assertIn(draw['selected'], (['qa'], ['qb']))
        self.assertEqual(self.draw(organizer).json()['draw'], draw)
        other = self.draw(organizer, {**BODY, 'teams': ['qa', 'qc']})
        self.assertEqual(other.status_code, 409, other.content)
        shown = member.get(DRAW).json()['draw']
        self.assertEqual(shown['selected'], draw['selected'])
        self.assertNotIn('drawn_by', shown)
        audit = organizer.get(f'/api/v1/tournaments/{TID}/audit-logs/').json()['items']
        self.assertEqual([item['detail'] for item in audit if item['action'] == 'qualification_draw'],
                         [{'draw_id': draw['id']}])

    def test_participants_strangers_and_unusable_requests_draw_nothing(self):
        self.assertEqual(self.draw(tests_roles.browser(self.a)).status_code, 403)
        outsider = tests_roles.browser(self.outsider)
        self.assertEqual(self.draw(outsider).status_code, 404)
        self.assertEqual(outsider.get(DRAW).status_code, 404)
        organizer = tests_roles.browser(self.org)
        for body in ({'teams': ['qa', 'qb'], 'slots': 1}, {**BODY, 'confirm': False}, {**BODY, 'slots': '1'},
                     {**BODY, 'slots': 2}, {**BODY, 'teams': ['qa', 'missing']}, {**BODY, 'teams': ['qa']},
                     {**BODY, 'selected': ['qa']}):
            with self.subTest(body=body):
                self.assertEqual(self.draw(organizer, body).status_code, 400)
        self.assertEqual(organizer.get(DRAW).json(), {'draw': None})
        self.assertIsNone(T.qualification(self.rt.tournaments, fixtures.ADM, TID))

    def test_recorded_draw_notifies_only_verified_tied_teams_and_retries(self):
        organizer = tests_roles.browser(self.org)
        participants = {'qa': tests_roles.browser(self.a), 'qb': tests_roles.browser(self.b)}
        captain = participants['qa']
        preference = captain.patch('/api/v1/me/notification-preferences/', {'email_enabled': False},
                                   content_type='application/json', HTTP_X_CSRFTOKEN=captain.csrf)
        self.assertEqual(preference.status_code, 200, preference.content)
        notify = N.notify

        def interrupted(center, event_type, *args, **kwargs):
            if event_type == 'qualification_draw_excluded':
                raise OSError('Fixture unavailable notification store')
            return notify(center, event_type, *args, **kwargs)

        with mock.patch.object(N, 'notify', side_effect=interrupted):
            response = self.draw(organizer)
        self.assertEqual(response.status_code, 200, response.content)
        draw = response.json()['draw']
        self.assertTrue(self.rt.tournaments.store.snapshot()['tournaments'][TID]['qualification_draw']['notice_pending'])
        selected, = draw['selected']
        inbox = f'/api/v1/notifications/?tournament_id={TID}'
        winner, = participants[selected].get(inbox).json()['items']
        self.assertEqual(winner['event_type'], 'qualification_draw_selected')

        # The retry runs even when the engine catalogue is temporarily unavailable.
        with mock.patch.object(M, 'load_engine_maps', side_effect=M.MapError('Fixture catalogue unavailable')):
            with self.assertRaises(M.MapError):
                self.rt.maintenance()
        self.assertEqual(self.draw(organizer).json(), {'draw': draw})
        self.assertNotIn('notice_pending', self.rt.tournaments.store.snapshot()['tournaments'][TID]['qualification_draw'])
        for team, client in participants.items():
            notice, = client.get(inbox).json()['items']
            event = 'qualification_draw_selected' if team == selected else 'qualification_draw_excluded'
            self.assertEqual((notice['event_type'], notice['email_status']),
                             (event, 'disabled' if team == 'qa' else 'pending'))
            if team == selected:
                self.assertEqual(notice['id'], winner['id'])
        notices = self.rt.notifications.store.snapshot()['notifications'].values()
        self.assertCountEqual([row['recipient'] for row in notices if row['tournament_id'] == TID],
                              ['roster-a', 'roster-b'])

    def test_pending_draw_does_not_publish_after_permanent_deletion(self):
        organizer = tests_roles.browser(self.org)
        with mock.patch.object(N, 'notify', side_effect=OSError):
            response = self.draw(organizer)
        self.assertEqual(response.status_code, 200, response.content)
        admin = tests_roles.browser(self.admin)
        deleted = admin.delete(f'/api/v1/tournaments/{TID}/', {'confirm': True, 'reason': 'Fixture finished'},
                               content_type='application/json', HTTP_X_CSRFTOKEN=admin.csrf)
        self.assertEqual(deleted.status_code, 200, deleted.content)
        self.assertEqual(NS.publish_qualification_notices(self.rt.tournaments, self.rt.registration,
                                                         self.rt.notifications), [])
        self.assertFalse(self.rt.notifications.store.snapshot()['notifications'])
