# SPDX-License-Identifier: AGPL-3.0-only
"""Uploading a form response sheet, its invitation codes, and one-step registration (CN-231)."""
import json

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase

from backend.registration import registration as G
from backend.registration.tests.test_spreadsheet import HEAD, team, xlsx
from . import tests as fixtures
from .models import AccountVerification

SHEET = [HEAD, team('Byte Raiders', 'sara@uni.edu', 'ali@uni.edu', captain_name='Sara', member_name='Ali'),
         team('Solo', 'nida@uni.edu', captain_name='Nida'), team('Broken', 'nope')]


class SpreadsheetImport(TestCase):
    @classmethod
    def setUpTestData(cls):
        fixtures.FeatureAPI.setUpTestData.__func__(cls)

    def setUp(self):
        fixture = fixtures.FeatureAPI()
        fixture.a = self.a
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.rt, self.now, self.make_cup = fixture.rt, fixture.now, fixture.make_cup
        self.make_cup('open', self.now + 2000, self.now + 3000)

    def upload(self, user, *, rows=SHEET, tid='open', key='sheet-one', name='responses.xlsx', **fields):
        browser = Client()
        if user is not None:
            browser.force_login(user)
        content = xlsx(rows) if name.endswith('.xlsx') else rows
        data = {'file': SimpleUploadedFile(name, content), **fields}
        return browser.post(f'/api/v1/tournaments/{tid}/roster/spreadsheet/', data, HTTP_IDEMPOTENCY_KEY=key)

    def roster(self):
        return G.list_roster(self.rt.registration, fixtures.ADM, 'open')

    def test_a_preview_changes_nothing(self):
        response = self.upload(self.admin)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body['columns'], HEAD)
        self.assertEqual(body['mapping']['team'], 1)
        self.assertEqual((len(body['teams']), body['new_participants'], [p['row'] for p in body['problems']]),
                         (2, 3, [4]))
        self.assertNotIn('codes', body)
        self.assertEqual(self.roster(), [])

    def test_applying_adds_everyone_and_returns_one_code_each(self):
        response = self.upload(self.admin, apply='true')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response['Cache-Control'], 'private, no-store')
        body = response.json()
        self.assertEqual((body['created'], body['rejected'], body['codes_unavailable']), (3, [], None))
        self.assertEqual(sorted((c['email'], c['name'], c['team_name']) for c in body['codes']), [
            ('ali@uni.edu', 'Ali', 'Byte Raiders'), ('nida@uni.edu', 'Nida', 'Solo'),
            ('sara@uni.edu', 'Sara', 'Byte Raiders')])
        self.assertEqual(len({c['code'] for c in body['codes']}), 3)
        stored = json.dumps(self.rt.registration.store.snapshot())
        for item in body['codes']:
            self.assertNotIn(item['code'], stored)
        self.assertNotIn('Nida', stored)      # names are not kept

        again = self.upload(self.admin, key='sheet-two', apply='true').json()
        self.assertEqual((again['codes'], again['already_had_code'], again['new_participants']), ([], 3, 0))

    def test_a_later_response_with_a_team_s_name_gets_no_code_for_that_team(self):
        self.upload(self.admin, apply='true')
        rows = [*SHEET[:3], team('Byte Raiders', 'stranger@uni.edu', captain_name='Eve')]
        body = self.upload(self.admin, rows=rows, key='sheet-two', apply='true', replace_codes='true').json()
        self.assertEqual((body['created'], [p['row'] for p in body['problems']]), (0, [4]))
        self.assertNotIn('stranger@uni.edu', [c['email'] for c in body['codes']])
        self.assertNotIn('stranger@uni.edu', [e['email'] for e in self.roster()])

    def test_only_an_admin_replaces_codes_for_a_lost_sheet(self):
        self.make_cup('mine', self.now + 2000, self.now + 3000)
        first = self.upload(self.admin, apply='true').json()['codes']
        replaced = self.upload(self.admin, key='sheet-two', apply='true', replace_codes='true').json()
        self.assertEqual(len(replaced['codes']), 3)
        self.assertFalse({c['code'] for c in first} & {c['code'] for c in replaced['codes']})
        old = next(c for c in first if c['email'] == 'nida@uni.edu')
        new = next(c for c in replaced['codes'] if c['email'] == 'nida@uni.edu')
        self.assertEqual(self.register('nida@uni.edu', old['code']).status_code, 409)      # revoked
        self.assertEqual(self.register('nida@uni.edu', new['code']).status_code, 201)
        organizer = self.upload(self.org, tid='cup', rows=[HEAD, team('Other', 'o@uni.edu')], apply='true',
                                replace_codes='true')
        self.assertEqual(organizer.status_code, 403)

    def test_only_staff_of_the_tournament_may_upload(self):
        for user, status in ((None, 401), (self.a, 404), (self.outsider, 404), (self.org, 404)):
            self.assertEqual(self.upload(user, apply='true').status_code, status, user)
        self.assertEqual(self.roster(), [])

    def test_bad_requests_are_refused_without_changes(self):
        for options in ({'name': 'responses.txt', 'rows': b'x'}, {'name': 'x.xlsx', 'rows': [HEAD]},
                        {'apply': 'yes'}, {'unknown': '1'}, {'mapping': '{'},
                        {'mapping': json.dumps({'team': 99, 'members': []}), 'apply': 'true'},
                        {'apply': 'true', 'key': 'has space'}):
            with self.subTest(options=str(options)[:60]):
                self.assertEqual(self.upload(self.admin, **options).status_code, 400)
        self.assertEqual(self.roster(), [])

    def test_a_chosen_column_mapping_is_used(self):
        rows = [['Squad', 'Who', 'Contact'], ['Rockets', 'Zed', 'zed@uni.edu']]
        asked = self.upload(self.admin, rows=rows).json()
        self.assertEqual((asked['teams'], asked['mapping']['team']), ([], None))
        mapping = json.dumps({'team': 0, 'members': [{'email': 2, 'name': 1}]})
        body = self.upload(self.admin, rows=rows, mapping=mapping, apply='true').json()
        self.assertEqual([(c['email'], c['name']) for c in body['codes']], [('zed@uni.edu', 'Zed')])

    def test_codes_wait_until_registration_is_published(self):
        with self.rt.tournaments.store.transaction() as state:
            state['tournaments']['open']['status'] = 'draft'
        body = self.upload(self.admin, apply='true').json()
        self.assertEqual((body['created'], body['codes']), (3, []))
        self.assertIn('draft', body['codes_unavailable'])

    def register(self, email, code, password='chosen-fixture-passphrase'):
        return Client().post('/api/v1/auth/register/', json.dumps({
            'tournament_id': 'open', 'email': email, 'invitation_code': code, 'password': password}),
            content_type='application/json')

    def test_a_code_from_the_sheet_registers_and_signs_in_without_an_email_step(self):
        code = next(c['code'] for c in self.upload(self.admin, apply='true').json()['codes']
                    if c['email'] == 'sara@uni.edu')
        response = self.register('sara@uni.edu', code)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual((response.json()['registration_status'], response.json()['email_verification_required']),
                         ('active', False))
        account = get_user_model().objects.get(username='sara@uni.edu')
        self.assertTrue(account.is_active)
        self.assertIsNotNone(AccountVerification.objects.get(user=account).verified_at)
        entry = next(e for e in self.roster() if e['email'] == 'sara@uni.edu')
        self.assertEqual(entry['status'], G.REGISTERED)
        client = Client()
        self.assertTrue(client.login(username='sara@uni.edu', password='chosen-fixture-passphrase'))
        self.assertEqual(client.get('/api/v1/me/').json()['memberships'][0]['tournament_id'], 'open')
        # The code is spent, and a wrong code never creates an account.
        self.assertNotEqual(self.register('sara@uni.edu', code, 'another-fixture-passphrase').status_code, 201)
        self.assertEqual(self.register('ali@uni.edu', 'AAAAA-AAAAA-AAAAA-AAAAA').status_code, 422)
        self.assertFalse(get_user_model().objects.filter(username='ali@uni.edu').exists())
