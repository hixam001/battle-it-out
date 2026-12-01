# SPDX-License-Identifier: AGPL-3.0-only
"""The qualification draw over HTTP with real sessions (BIO-303, CN-173)."""
import json

from django.test import TestCase

from backend.tournaments import tournaments as T
from . import tests as fixtures
from . import tests_roles
from .models import OrganizerAssignment

TID = 'qualify'
DRAW = f'/api/v1/tournaments/{TID}/qualification-draw/'
BODY = {'teams': ['qa', 'qb'], 'slots': 1, 'confirm': True}


class QualificationAPI(TestCase):
    @classmethod
    def setUpTestData(cls):
        fixtures.FeatureAPI.setUpTestData.__func__(cls)
        OrganizerAssignment.objects.create(user=cls.org, tournament_id=TID)

    def setUp(self):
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
