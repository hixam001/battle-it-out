# SPDX-License-Identifier: AGPL-3.0-only
"""One whole tournament over the HTTP API with the real service processes and engine (BIO-708 / BIO-802).

FLOW-02 to FLOW-06 and the archive and permanent deletion parts of FLOW-08: accounts register themselves, upload bots, and the shipped
worker and maintenance commands check them, draw the bracket and play every match. The API and
subprocesses use the same disposable PostgreSQL service stores. Run with `BIO_INTEGRATION=1`
and the pinned engine; it takes about two minutes and is skipped otherwise.
"""
import gzip
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TransactionTestCase, override_settings
from psycopg.conninfo import make_conninfo

from backend.match_orchestrator import maps as M
from backend.match_orchestrator.tests.test_maps import ENGINE, REAL_JARS
from backend.services.email_alert_receipts import POSTGRES_ENV
from backend.services.storage_readiness import service_postgres_targets
from backend.submission_bundle import bundle as BU
from backend.submission_bundle.tests.test_bundle import archive
from . import domain as D
from .models import Identity
from .postgres_library_suite import IMPORTS

REPO = Path(__file__).resolve().parents[2]
BOT = REPO / 'backend/battlecode26-scaffold/src/examplefuncsplayer_py/bot.py'
PASSWORD = 'acceptance-fixture-passphrase'
CAPTAINS = {'alpha': 'alpha@uni.edu', 'beta': 'beta@uni.edu', 'gamma': 'gamma@uni.edu', 'delta': 'delta@uni.edu'}
PLAYING = ('alpha', 'beta', 'gamma')   # delta registers and never uploads
# Long enough to register and upload; the draw waits for it.
DEADLINE_SECONDS = 45
SENT = {}


def capture_sender(*, email, token, expires_in):
    SENT[email] = token


class Account:
    """A browser session against the real routes, including CSRF."""

    def __init__(self, test):
        self.test = test
        self.browser = Client(enforce_csrf_checks=True)
        self.keys = 0

    def headers(self):
        self.keys += 1
        token = self.browser.get('/api/v1/auth/session/').json()['csrf']
        return {'HTTP_X_CSRFTOKEN': token, 'HTTP_IDEMPOTENCY_KEY': f'acceptance-{id(self)}-{self.keys}'}

    def expect(self, response, status):
        self.test.assertEqual(response.status_code, status, getattr(response, 'content', response))
        return response

    def get(self, path, status=200):
        return self.expect(self.browser.get('/api/v1/' + path), status)

    def send(self, method, path, data, status=200):
        response = self.browser.generic(method, '/api/v1/' + path, json.dumps(data),
                                        content_type='application/json', **self.headers())
        return self.expect(response, status).json()

    def post(self, path, data, status=200):
        return self.send('POST', path, data, status)

    def upload(self, path, source, status, *, filename='bot.py'):
        response = self.browser.post('/api/v1/' + path, {'file': SimpleUploadedFile(filename, source)},
                                     **self.headers())
        return self.expect(response, status).json()

    def login(self, username):
        self.post('auth/login/', {'username': username, 'password': PASSWORD})
        return self


@skipUnless(os.environ.get('BIO_INTEGRATION') == '1' and REAL_JARS,
            'set BIO_INTEGRATION=1 with the pinned engine jar for the web acceptance run')
class TournamentAcceptance(TransactionTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.data = Path(directory.name) / 'state'
        self.addCleanup(self.unlock)
        override = override_settings(BIO_DATA_DIR=self.data, BIO_ENGINE_JAR=REAL_JARS[0],
                                     BIO_VERIFICATION_SENDER=__name__ + '.capture_sender')
        override.enable()
        self.addCleanup(override.disable)
        self.config = Path(directory.name) / 'service.json'
        self.config.write_text(json.dumps({'data_dir': str(self.data), 'engine_jar': str(REAL_JARS[0])}))
        database = connection.settings_dict
        dsn = make_conninfo(dbname=database['NAME'], user=database['USER'], password=database['PASSWORD'],
                            host=database['HOST'], port=database['PORT'], options='-c lock_timeout=10000')
        self.enterContext(patch.dict(os.environ, dict.fromkeys((*IMPORTS, POSTGRES_ENV), dsn)))
        for command in IMPORTS.values():
            call_command(command, '--empty', stdout=io.StringIO())
        self.assertEqual(len(service_postgres_targets(self.data, include_email_alerts=True)), 8)
        self.assertTrue(self.service('check-worker')['checks']['postgres_stores'])
        SENT.clear()

    def unlock(self):
        for folder in (self.data / 'submissions').glob('*'):
            if folder.is_dir():
                folder.chmod(0o700)

    def service(self, role):
        process = subprocess.run(
            [sys.executable, '-m', 'backend.services.runner', '--config', str(self.config), role, '--once'],
            cwd=REPO, capture_output=True, text=True, timeout=400)
        self.assertEqual(process.returncode, 0, process.stderr + process.stdout)
        return json.loads(process.stdout)

    def test_registration_to_archive(self):
        users = get_user_model().objects
        users.create_superuser('acceptance-admin', password=PASSWORD)
        organizer_user = users.create_user('acceptance-organizer', password=PASSWORD)
        Identity.objects.create(user=organizer_user, role='organizer')
        admin = Account(self).login('acceptance-admin')
        organizer = Account(self).login('acceptance-organizer')

        # FLOW-02: draft, approval, open registration.
        deadline = time.time() + DEADLINE_SECONDS
        stamp = datetime.fromtimestamp(deadline, UTC).isoformat()
        draft = organizer.post('tournaments/', {
            'name': 'Acceptance cup', 'description': 'Local acceptance run.',
            'registration_deadline': stamp, 'submission_deadline': stamp}, 201)
        tid = draft['id']
        root = f'tournaments/{tid}/'
        review = organizer.post(root + 'submit-for-approval/', {'expected_version': draft['version']})
        approved = admin.post(root + 'approve/', {'confirm': True, 'expected_version': review['version']})
        organizer.post(root + 'open-registration/', {'expected_version': approved['version']})

        # An operator stores the map pool; staff select it over HTTP.
        M.create_pool(D.runtime().flow.store, 'acceptance-pool', M.load_engine_maps(REAL_JARS[0]), ENGINE,
                      play=['DefaultSmall'], tiebreak_normal=['jail'], tiebreak_final=['jail', 'pipes', 'keepout'])
        version = organizer.get(root + 'map-pool/').json()['version']
        organizer.send('PUT', root + 'map-pool/', {'map_pool_id': 'acceptance-pool', 'expected_version': version})

        # FLOW-03: roster, codes, self-registration and verification.
        organizer.post(root + 'roster/import/', {'rows': [
            {'email': email, 'team_key': team, 'team_name': team.title(), 'member_number': 1, 'role': 'captain'}
            for team, email in CAPTAINS.items()]})
        entries = organizer.get(root + 'roster/').json()['items']
        issued = organizer.post(root + 'invitation-codes/', {'roster_entry_ids': [e['id'] for e in entries]})
        codes = {item['entry_id']: item['code'] for item in issued['issued']}
        players = {}
        for entry in entries:
            player = Account(self)
            player.post('auth/register/', {'tournament_id': tid, 'email': entry['email'],
                                           'invitation_code': codes[entry['id']], 'password': PASSWORD}, 201)
            player.post('auth/verify-email/', {'token': SENT[entry['email']], 'password': PASSWORD})
            players[entry['team_key']] = player.login(entry['email'])
        alpha = players['alpha']
        alpha.send('PATCH', 'me/notification-preferences/', {'email_enabled': False})
        deadline += 5
        extension = admin.post(root + 'extend-deadline/', {
            'deadline_type': 'submission', 'new_deadline': datetime.fromtimestamp(deadline, UTC).isoformat(),
            'reason': 'Allow an extra upload window.', 'confirm': True,
        })
        self.assertEqual((extension['affected_participants'], extension['notification_status']), (4, 'published'))
        organizer.post(root + 'announcements/', {'headline': 'Upload your bot', 'message': 'Good luck.'}, 201)

        # FLOW-04: a rejected upload, then valid ones checked by the worker.
        bot = BOT.read_bytes()
        mine = lambda team: f'{root}teams/{team}/submissions/'
        refused = players['alpha'].upload(mine('alpha'), b'import os\n\ndef turn():\n    pass\n', 422)
        self.assertTrue(refused['error']['details']['reasons'])
        bundled = archive({
            'bot.py': b'from biohelpers import clamp\nfrom strategy import turn as play_turn\n\n'
                      b'def turn():\n    if clamp(1, 0, 2) == 1:\n        play_turn()\n',
            'strategy.py': bot,
            'requirements.json': b'{"biohelpers":"1.0.0"}',
        })
        uploaded = {'alpha': alpha.upload(mine('alpha'), bundled, 201, filename='strategy.zip')}
        self.assertEqual(uploaded['alpha']['format'], 'python-bundle')
        for team in PLAYING[1:]:
            uploaded[team] = players[team].upload(mine(team), bot, 201)
        self.assertEqual(self.service('worker'), {'ran': len(PLAYING), 'dead': 0})
        for team in PLAYING:
            versions = players[team].get(mine(team)).json()['items']
            active, = [item for item in versions if item['is_active']]
            self.assertEqual(active['validation_status'], 'valid')
            self.assertEqual((active['id'], active['content_hash']),
                             (uploaded[team]['id'], uploaded[team]['content_hash']))
        versions = alpha.get(mine('alpha')).json()['items']
        self.assertEqual({version['id']: version['validation_status'] for version in versions}, {
            uploaded['alpha']['id']: 'valid', refused['error']['details']['submission_id']: 'invalid',
        })
        players['beta'].get(mine('alpha'), 404)
        bundle_download = root + f"submissions/{uploaded['alpha']['id']}/download/"
        for reader in (alpha, organizer):
            response = reader.get(bundle_download)
            self.assertEqual(response['Cache-Control'], 'private, no-store')
            self.assertEqual(response['Content-Type'], 'application/zip')
            contents = BU.unpack(b''.join(response.streaming_content))
            self.assertEqual(contents, BU.unpack(bundled))
            self.assertEqual(BU.digest(contents), uploaded['alpha']['content_hash'])
        players['beta'].get(bundle_download, 404)
        organizer.upload(mine('alpha'), bundled, 403, filename='strategy.zip')

        # FLOW-05: the draw after the deadline, then one organizer start per round.
        time.sleep(max(0, deadline - time.time()) + 1)
        late = players['alpha'].upload(mine('alpha'), bot, 409)
        self.assertEqual(late['error']['code'], 'STATE_CONFLICT')
        drawn = organizer.post(root + 'bracket/generate/', {'confirm': True})
        self.assertEqual(drawn['excluded'], ['delta'])
        rounds = len(drawn['bracket']['rounds'])
        self.assertEqual(rounds, 2)
        for number in range(1, rounds + 1):
            organizer.post(f'{root}rounds/{number}/start/',
                           {'confirm': True, 'idempotency_key': f'acceptance-round-{number}'})
            self.assertEqual(self.service('worker'), {'ran': 1, 'dead': 0})
        # FLOW-06: results, logs, replay, live board, notices and a dispute.
        # The worker's result is visible before the timer marks the tournament complete.
        bracket = alpha.get(root + 'bracket/').json()['bracket']
        for round_record in bracket['rounds']:
            for pairing in round_record['matches']:
                if pairing['series'] is None:
                    continue
                game_id = pairing['series']['games'][0]['match_id']
                recorded = organizer.get(f'matches/{game_id}/').json()['series']
                self.assertEqual(set(recorded['versions'].values()),
                                 {uploaded[pairing[side]]['id'] for side in ('a', 'b')})
                self.assertIn(recorded['result']['result_type'], ('normal', 'tiebreak', 'coin_flip'))
        champion = bracket['champion']
        self.assertIn(champion, PLAYING)
        final, = bracket['rounds'][-1]['matches']
        series = final['series']
        match_id = series['games'][-1]['match_id']
        loser = final['b'] if final['winner'] == final['a'] else final['a']
        player = players[loser]
        detail = player.get(f'matches/{match_id}/').json()
        self.assertEqual(organizer.get(f'matches/{match_id}/').json()['series'], detail['series'])
        outsider = users.create_user('acceptance-outsider', password=PASSWORD)
        ordinary = Account(self).login(outsider.get_username())
        ordinary.get(root + 'bracket/', 404)
        ordinary.get(f'matches/{match_id}/', 404)
        ordinary.get(f'matches/{match_id}/replay/', 404)
        Account(self).get(root + 'bracket/', 401)
        self.assertEqual(detail['series']['status'], 'completed')
        self.assertEqual(self.service('maintenance')['completed'], 1)
        events = player.get(f'matches/{match_id}/logs/').json()['items']
        self.assertEqual(events[0]['event'], 'match.start')
        self.assertEqual(events[-1]['event'], 'match.end')
        self.assertEqual(player.get(f'matches/{match_id}/replay-status/').json()['status'], 'available')
        replay = player.get(f'matches/{match_id}/replay/')
        self.assertGreater(len(gzip.GzipFile(fileobj=io.BytesIO(b''.join(replay.streaming_content))).read()), 0)
        live = player.get(root + 'live/').json()['items']
        self.assertTrue(all(item['board'] and item['board']['finished'] for item in live))
        board = next(item['board'] for item in live if item['match_id'] == match_id)
        totals = detail['series']['games'][-1]['team_totals']
        self.assertEqual(totals, {
            'A' if team['team'] == 1 else 'B': {
                'robots_alive': team['alive_kings'] + team['alive_rats'], 'cheese_reserve': team['cheese_reserve'],
            } for team in board['teams']
        })
        self.assertEqual(set(totals), {'A', 'B'})
        kinds = {item['event_type'] for item in player.get('notifications/?limit=50').json()['items']}
        self.assertLessEqual({'announcement', 'validation_accepted', 'match_result'}, kinds)
        inbox = alpha.get('notifications/?limit=50').json()['items']
        for event in ('deadline_extended', 'match_result'):
            emails = {item['email_status'] for item in inbox if item['event_type'] == event}
            self.assertEqual(emails, {'disabled'})
        excluded = {item['event_type'] for item in players['delta'].get('notifications/').json()['items']}
        self.assertIn('team_excluded', excluded)
        filed = player.post(root + 'disputes/', {'series_id': series['id'], 'title': 'Review the final',
                                                 'description': 'Acceptance dispute.'}, 201)
        organizer.post(f'{root}disputes/{filed["id"]}/', {
            'expected_version': filed['version'], 'status': 'rejected', 'resolution': 'The recorded result stands.'})
        review_notice, = [item for item in player.get('notifications/?limit=50').json()['items']
                          if item['event_type'] == 'dispute_status_changed']
        self.assertEqual(review_notice['title'], 'A match dispute was updated')
        analytics = organizer.get(root + 'analytics/').json()
        self.assertEqual(analytics['totals']['teams'], len(PLAYING))
        self.assertEqual(analytics['totals']['platform_failures'], 0)

        # FLOW-08: archive removes replays and keeps the results.
        worker_replays = list((self.data / 'out' / 'matches').glob('*/*/*.bc26'))
        self.assertTrue(worker_replays)
        archived = organizer.post(root + 'archive/', {'confirm': True})
        self.assertEqual(archived, {'status': 'archived', 'replays_deleted': True})
        self.assertTrue(all(not path.exists() for path in worker_replays))
        self.service('maintenance')
        player.get(f'matches/{match_id}/replay/', 410)
        player.get(root + 'live/', 410)
        self.assertEqual(player.get(f'matches/{match_id}/').json(), detail)
        self.assertFalse((self.data / 'replays' / tid).exists())
        self.assertEqual(list((self.data / 'live').glob('*.json')), [])
        self.assertEqual(player.get(root + 'bracket/').json()['bracket']['champion'], champion)
        player.get(f'matches/{match_id}/logs/')
        audit = admin.get(f'admin/audit-logs/?tournament_id={tid}&limit=200').json()['items']
        self.assertLessEqual({'roster_import', 'register_claim', 'register_verified', 'upload', 'approve',
                              'dispute_opened', 'dispute_updated', 'archive'},
                             {item['action'] for item in audit})
        status = self.service('status')
        self.assertEqual((status['open_incidents'], status['queue'].get('dead', 0)), (0, 0))

        # FLOW-08: permanent deletion removes the real worker's files and keeps the audit.
        submissions = D.runtime().flow.registry.store.snapshot()['submissions']
        checks = [self.data / 'out' / 'checks' / sid for sid in submissions]
        self.assertTrue(any(folder.is_dir() for folder in checks))
        self.assertTrue(list((self.data / 'out' / 'matches').iterdir()))
        preview = admin.get(root + 'deletion-preview/').json()
        self.assertEqual((preview['deletable'], preview['counts']['submissions']), (True, len(submissions)))
        history = {item['id'] for item in admin.get(
            f'admin/audit-logs/?tournament_id={tid}&limit=200').json()['items']}
        organizer.send('DELETE', root, {'confirm': True, 'reason': 'Acceptance run finished.'}, 403)
        admin.send('DELETE', root, {'confirm': False, 'reason': 'Acceptance run finished.'}, 400)
        admin.send('DELETE', root, {'confirm': True, 'reason': ''}, 400)
        gone = admin.send('DELETE', root, {'confirm': True, 'reason': 'Acceptance run finished.'})
        self.assertEqual((gone['status'], gone['operational_data']), ('deleted', 'removed'))
        self.assertFalse(any(folder.exists() for folder in checks))
        self.assertEqual(list((self.data / 'out' / 'matches').iterdir()), [])
        self.assertEqual([p for p in (self.data / 'submissions').iterdir() if p.is_dir()], [])
        kept = {item['id'] for item in admin.get(
            f'admin/audit-logs/?tournament_id={tid}&limit=200').json()['items']}
        self.assertLessEqual(history, kept)
        self.assertEqual(self.service('maintenance')['completed'], 0)
        self.assertEqual(self.service('worker'), {'ran': 0, 'dead': 0})
        for name in ('tournaments', 'registration', 'queue', 'registry', 'matches', 'replays', 'notifications'):
            self.assertFalse((self.data / f'{name}.json').exists(), name)
