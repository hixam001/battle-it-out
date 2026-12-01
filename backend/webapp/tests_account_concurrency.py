# SPDX-License-Identifier: AGPL-3.0-only
"""Simultaneous registrations of one email create one account that matches one password."""
import json
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client, TransactionTestCase, override_settings

from backend.registration import registration as G
from backend.submission_registry import registry as R
from backend.tournaments import tournaments as T
from . import domain as D

ADM = R.Actor('staff', 'admin')


class RegistrationConcurrency(TransactionTestCase):
    def test_two_passwords_racing_for_one_code_leave_one_usable_account(self):
        with tempfile.TemporaryDirectory() as root, override_settings(BIO_DATA_DIR=Path(root)):
            rt, now = D.runtime(), time.time()
            T.create(rt.tournaments, ADM, 'cup', 'Cup', '', now + 2000, now + 3000, idempotency_key='cup')
            T.approve(rt.tournaments, ADM, 'cup', confirm=True)
            T.open_registration(rt.tournaments, ADM, 'cup')
            G.import_roster(rt.registration, ADM, 'cup', [
                {'email': 'race@uni.edu', 'team_key': 'race', 'team_name': 'Race',
                 'member_number': 1, 'role': 'captain'}])
            code = G.issue_codes(rt.registration, ADM, 'cup')['issued'][0]['code']
            start = Barrier(2)

            def send(password):
                try:
                    start.wait(10)
                    response = Client().post('/api/v1/auth/register/', json.dumps({
                        'tournament_id': 'cup', 'email': 'race@uni.edu', 'invitation_code': code,
                        'password': password}), content_type='application/json')
                    return password, response.status_code
                finally:
                    connection.close()

            with ThreadPoolExecutor(2) as pool:
                outcomes = dict(pool.map(send, ('first-fixture-passphrase', 'second-fixture-passphrase')))
            self.assertEqual(sorted(outcomes.values()), [201, 409])
            account = get_user_model().objects.get()
            winner = next(password for password, status in outcomes.items() if status == 201)
            self.assertTrue(account.check_password(winner))
            self.assertEqual(len(G.memberships(rt.registration, account.identity.roster_user_id)), 1)
