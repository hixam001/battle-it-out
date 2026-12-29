# SPDX-License-Identifier: AGPL-3.0-only
"""Regression tests for the application security audit (docs/security/SECURITY_FINDINGS.md)."""
import base64
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from backend.bot_validator import bounded
from backend.submission_registry import registry as R
from backend.work_queue import jobs as J

from . import attempts, delivery, network, views
from . import second_factor as SF
from . import tests as fixtures
from .models import Dispute, Identity, LoginAttempt, Receipt, SecondFactor
from .settings import trusted_proxies

ROOT = Path(__file__).resolve().parents[2]
PASSWORD = 'test-fixture-passphrase'


class Browser:
    """A real browser session: CSRF enforced."""

    def __init__(self):
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/api/v1/auth/session/').json()['csrf']

    def refresh(self):
        self.csrf = self.client.get('/api/v1/auth/session/').json()['csrf']

    def post(self, path, body, **extra):
        return self.client.post(path, json.dumps(body), content_type='application/json', HTTP_X_CSRFTOKEN=self.csrf,
                                **extra)

    def login(self, username, password, code=None, **extra):
        if self.client.cookies.get('csrftoken'):
            self.csrf = self.client.cookies['csrftoken'].value
        body = {'username': username, 'password': password, **({'code': code} if code else {})}
        return self.post('/api/v1/auth/login/', body, **extra)


class LoginLimit(TestCase):
    """SEC-005."""

    def test_spacing_and_case_variants_of_an_email_share_one_limit(self):
        browser = Browser()
        variants = ['victim@uni.edu' + ' ' * n for n in range(5)] + [' ' * n + 'VICTIM@uni.edu' for n in range(1, 6)]
        for n, name in enumerate(variants):   # a new source each time: only the account limit can apply
            self.assertEqual(browser.login(name, 'wrong', REMOTE_ADDR=f'192.0.2.{n}').status_code, 401, name)
        blocked = browser.login('\tvictim@uni.edu', 'wrong', REMOTE_ADDR='192.0.2.200')
        self.assertEqual(blocked.status_code, 429)

    def test_an_ipv6_subscriber_block_is_one_source(self):
        browser = Browser()
        for n in range(attempts.LIMIT):
            browser.login(f'nobody-{n}', 'wrong', REMOTE_ADDR=f'2001:db8:1:2::{n + 1}')
        self.assertEqual(browser.login('another', 'wrong', REMOTE_ADDR='2001:db8:1:2:ffff::9').status_code, 429)
        self.assertEqual(browser.login('another', 'wrong', REMOTE_ADDR='2001:db8:1:3::1').status_code, 401)


class RequestSize(TestCase):
    """SEC-006."""

    def test_an_oversized_upload_is_refused_before_it_is_read(self):
        browser = Browser()
        big = SimpleUploadedFile('x.bin', b'0' * (3 * 1024 * 1024))
        response = browser.client.post('/api/v1/auth/login/', {'file': big})   # no sign-in, no CSRF header
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()['error']['code'], 'FILE_TOO_LARGE')

    def test_an_oversized_json_body_is_refused(self):
        response = Client().post('/api/v1/auth/register/', 'x' * (2 * 1024 * 1024 + 1),
                                 content_type='application/json')
        self.assertEqual(response.status_code, 413)

    def test_an_ordinary_request_is_unaffected(self):
        self.assertEqual(Browser().login('nobody', 'wrong').status_code, 401)


@override_settings(BIO_TRUSTED_PROXIES=trusted_proxies('10.0.0.0/8, ::1, unix'))
class ForwardedAddress(SimpleTestCase):
    """SEC-008."""

    def seen(self, peer, forwarded=None, proto=None):
        extra = {'REMOTE_ADDR': peer}
        if forwarded is not None:
            extra['HTTP_X_FORWARDED_FOR'] = forwarded
        if proto is not None:
            extra['HTTP_X_FORWARDED_PROTO'] = proto
        request = RequestFactory().get('/', **extra)
        network.ClientAddressMiddleware(lambda r: None)(request)
        return request.META['REMOTE_ADDR'], request.META.get('HTTP_X_FORWARDED_PROTO')

    def test_a_listed_proxy_supplies_the_caller(self):
        self.assertEqual(self.seen('10.1.1.1', '203.0.113.7', 'https'), ('203.0.113.7', 'https'))
        self.assertEqual(self.seen('', '203.0.113.7')[0], '203.0.113.7')

    def test_a_port_added_by_the_proxy_is_dropped(self):
        self.assertEqual(self.seen('10.1.1.1', '203.0.113.7:5678')[0], '203.0.113.7')
        self.assertEqual(self.seen('10.1.1.1', '[2001:db8::9]:443')[0], '2001:db8::9')

    def test_what_the_caller_wrote_is_ignored(self):
        self.assertEqual(self.seen('10.1.1.1', '1.1.1.1, 203.0.113.7, 10.2.2.2')[0], '203.0.113.7')

    def test_an_unlisted_peer_cannot_forward_anything(self):
        self.assertEqual(self.seen('198.51.100.9', '203.0.113.7', 'https'), ('198.51.100.9', None))

    def test_a_malformed_or_missing_header_keeps_the_peer(self):
        self.assertEqual(self.seen('10.1.1.1', 'nonsense')[0], '10.1.1.1')
        self.assertEqual(self.seen('10.1.1.1')[0], '10.1.1.1')

    @override_settings(BIO_TRUSTED_PROXIES=())
    def test_without_a_listed_proxy_nothing_changes(self):
        self.assertEqual(self.seen('10.1.1.1', '203.0.113.7', 'https'), ('10.1.1.1', 'https'))

    def test_a_bad_proxy_list_stops_start_up(self):
        with self.assertRaises(ImproperlyConfigured):
            trusted_proxies('10.0.0.1/8')


class ProductionSettings(SimpleTestCase):
    """SEC-009. The settings module is loaded in a fresh process without debug mode."""

    def load(self, **env):
        base = {'PATH': os.environ.get('PATH', ''), 'BIO_WEB_SECRET_KEY': 'k' * 50}
        code = ('import json; from backend.webapp import settings as s; print(json.dumps('
                '[s.SECURE_SSL_REDIRECT, s.SECURE_HSTS_SECONDS, s.SESSION_COOKIE_SECURE, s.CSRF_COOKIE_SECURE,'
                ' getattr(s, "SECURE_PROXY_SSL_HEADER", None), s.DATABASES["default"].get("OPTIONS")]))')
        return subprocess.run([sys.executable, '-c', code], cwd=ROOT, env=base | env, capture_output=True, text=True)

    def test_https_is_required_by_default(self):
        self.assertEqual(json.loads(self.load().stdout), [True, 3600, True, True, None, None])

    def test_proxy_and_database_tls_are_opt_in(self):
        out = self.load(BIO_WEB_TRUSTED_PROXIES='127.0.0.1', BIO_PGSSLMODE='verify-full')
        self.assertEqual(json.loads(out.stdout)[4:], [['HTTP_X_FORWARDED_PROTO', 'https'], {'sslmode': 'verify-full'}])

    def test_a_short_signing_key_stops_start_up(self):
        out = self.load(BIO_WEB_SECRET_KEY='short')
        self.assertNotEqual(out.returncode, 0)
        self.assertIn('at least 32 characters', out.stderr)

    def test_api_responses_carry_a_closed_content_security_policy(self):
        policy = Client().get('/api/v1/health/')['Content-Security-Policy']
        self.assertIn("default-src 'none'", policy)
        self.assertIn("frame-ancestors 'none'", policy)

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_plain_http_is_redirected_except_health(self):
        self.assertEqual(Client().get('/api/v1/auth/session/').status_code, 301)
        self.assertEqual(Client().get('/api/v1/health/').status_code, 200)


class CostlyActions(TestCase):
    """SEC-007 and the same limit on disputes."""

    @classmethod
    def setUpTestData(cls):
        fixtures.FeatureAPI.setUpTestData.__func__(cls)

    # the tournament fixture of the main web tests
    setUp = fixtures.FeatureAPI.setUp
    unlock = fixtures.FeatureAPI.unlock
    make_cup = fixtures.FeatureAPI.make_cup
    register = fixtures.FeatureAPI.register
    url = fixtures.FeatureAPI.url
    post = fixtures.FeatureAPI.post
    make_upload_target = fixtures.FeatureAPI.make_upload_target
    upload_file = fixtures.FeatureAPI.upload_file

    def test_a_captain_cannot_flood_the_check_queue(self):
        path = self.make_upload_target()
        for n in range(attempts.UPLOADS_PER_TEAM):
            self.assertEqual(self.upload_file(path, raw=fixtures.BOT + b'#%d\n' % n, key=f'k{n}').status_code, 201)
        over = self.upload_file(path, raw=fixtures.BOT + b'#over\n', key='over')
        self.assertEqual(over.status_code, 429, over.data)
        self.assertEqual(over.data['error']['code'], 'RATE_LIMITED')
        retry = self.upload_file(path, raw=fixtures.BOT + b'#0\n', key='k0')   # a lost response can be retried
        self.assertEqual(retry.status_code, 201, retry.data)
        checks = [j for j in J.list_jobs(self.rt.flow.queue) if j['kind'] == J.CHECK_SUBMISSION]
        self.assertEqual(len(checks), attempts.UPLOADS_PER_TEAM)

    def test_a_refused_upload_is_counted_every_time(self):
        path = self.make_upload_target()
        for _ in range(attempts.UPLOADS_PER_TEAM):      # nothing is stored, so the same key is no retry
            self.assertEqual(self.upload_file(path, name='bot.zip', raw=b'not a zip').status_code, 422)
        self.assertEqual(self.upload_file(path, name='bot.zip', raw=b'not a zip').status_code, 429)

    def test_the_source_check_runs_outside_the_tournament_lock(self):
        path = self.make_upload_target()
        locked = []
        real, check = self.rt.tournaments.store.transaction, R.check_upload

        @contextlib.contextmanager
        def watched():
            with real() as state:
                locked.append(True)
                yield state
                locked.pop()

        def checked(*args, **kw):
            self.assertEqual(locked, [])
            return check(*args, **kw)
        with mock.patch.object(self.rt.tournaments.store, 'transaction', watched), \
                mock.patch.object(R, 'check_upload', side_effect=checked) as called:
            self.assertEqual(self.upload_file(path).status_code, 201)
            self.assertEqual(called.call_count, 1)
            self.assertEqual(self.upload_file(path).status_code, 201)    # a retry returns the stored version
            self.assertEqual(called.call_count, 1)

    def test_a_source_check_that_cannot_run_stores_nothing(self):
        path = self.make_upload_target()
        with mock.patch.object(bounded.subprocess, 'run', side_effect=OSError(12, 'no memory')):
            self.assertEqual(self.upload_file(path).status_code, 503)
        self.assertEqual(self.upload_file(path).status_code, 201)

    def test_an_official_round_goes_ahead_of_waiting_checks(self):
        J.enqueue_check(self.rt.flow.queue, 'waiting-check')
        J.enqueue_round(self.rt.flow.queue, 'later-cup', 1)
        claimed = []
        while (claim := J.claim_next(self.rt.flow.queue, 'worker')) is not None:
            claimed.append(claim.payload)
        self.assertLess(claimed.index({'bracket_id': 'later-cup', 'round_no': 1}),
                        claimed.index({'submission_id': 'waiting-check'}))

    def test_dispute_actions_are_limited_and_replays_are_free(self):
        body = {'series_id': self.sid, 'title': 'Review match', 'description': 'Please review.'}
        for n in range(attempts.DISPUTE_ACTIONS_PER_USER):
            self.assertEqual(self.post(self.url('disputes/'), body, key=f'd{n}').status_code, 201)
        receipts = Receipt.objects.count()
        over = self.post(self.url('disputes/'), body, key='over')
        self.assertEqual(over.status_code, 429, over.data)
        self.assertEqual((Dispute.objects.count(), Receipt.objects.count()),
                         (attempts.DISPUTE_ACTIONS_PER_USER, receipts))
        self.assertEqual(self.post(self.url('disputes/'), body, key='d0').status_code, 201)
        item = Dispute.objects.first()
        comment = self.post(self.url(f'disputes/{item.pk}/'), {'expected_version': item.version, 'message': 'More'},
                            key='comment')
        self.assertEqual(comment.status_code, 429)
        LoginAttempt.objects.all().delete()   # the window passes
        self.assertEqual(self.post(self.url('disputes/'), body, key='over').status_code, 201)


# Every route that deliberately answers someone who is not signed in. A new route must refuse anonymous
# callers or be added here, which puts the choice in review.
PUBLIC_ROUTES = {
    'api/v1/health/', 'api/v1/ready/', 'api/v1/dependencies/', 'api/v1/auth/session/', 'api/v1/auth/login/',
    'api/v1/auth/register/', 'api/v1/auth/verify-email/', 'api/v1/auth/verify-email/resend/',
    'api/v1/auth/password-reset/', 'api/v1/auth/password-reset/confirm/',
}


class AnonymousAccess(TestCase):
    def test_every_other_route_refuses_an_anonymous_caller(self):
        from .urls import urlpatterns
        client, answered = Client(), []
        for pattern in urlpatterns:
            route = str(pattern.pattern)
            if route in PUBLIC_ROUTES:
                continue
            path = '/' + re.sub(r'<uuid:\w+>', '00000000-0000-0000-0000-000000000000', route)
            path = re.sub(r'<int:\w+>', '1', re.sub(r'<(str:|slug:)?\w+>', 'x', path))
            for method in ('get', 'post', 'put', 'patch', 'delete'):
                status = getattr(client, method)(path).status_code
                if status not in (401, 403, 404, 405):
                    answered.append((method, route, status))
        self.assertGreater(len(urlpatterns), 50)
        self.assertEqual(answered, [])


def app_code(secret, offset=0):
    return SF.code_at(secret, int(time.time() // SF.STEP) + offset)


class AuthenticatorCodes(TestCase):
    """SEC-012: Admin and Organizer accounts."""

    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.admin = users.create_superuser('boss', 'boss@uni.edu', PASSWORD)
        cls.organizer = users.create_user('org', password=PASSWORD)
        Identity.objects.create(user=cls.organizer, role='organizer')
        cls.participant = users.create_user('player', password=PASSWORD)
        Identity.objects.create(user=cls.participant, role='participant')

    def setUp(self):
        # Signed-in pages build the service runtime. The configured data directory must stay untouched:
        # CI seeds the browser tests into it after these tests.
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        settings_override = override_settings(BIO_DATA_DIR=Path(directory.name))
        settings_override.enable()
        self.addCleanup(settings_override.disable)

    def test_the_code_matches_the_published_test_vectors(self):
        secret = base64.b32encode(b'12345678901234567890').decode()
        for at, expected in ((59, '287082'), (1111111109, '081804'), (1234567890, '005924'), (2000000000, '279037')):
            self.assertEqual(SF.code_at(secret, at // SF.STEP), expected)

    def enrol(self, browser, user):
        self.assertEqual(browser.login(user.username, PASSWORD).status_code, 200)
        browser.refresh()
        started = browser.post('/api/v1/me/second-factor/', {'password': PASSWORD})
        self.assertEqual(started.status_code, 200, started.content)
        secret = started.json()['secret']
        self.assertIn(secret, started.json()['uri'])
        confirmed = browser.post('/api/v1/me/second-factor/confirm/', {'code': app_code(secret, -1)})
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        return secret, confirmed.json()['backup_codes']

    @override_settings(BIO_STAFF_SECOND_FACTOR=True)
    def test_a_staff_account_reaches_nothing_until_it_has_set_up_a_code(self):
        for user in (self.admin, self.organizer):
            with self.subTest(user=user.username):
                browser = Browser()
                signed_in = browser.login(user.username, PASSWORD)
                self.assertEqual(signed_in.json()['user']['second_factor'], 'setup')
                refused = browser.client.get('/api/v1/tournaments/')
                self.assertEqual(refused.status_code, 403)
                self.assertEqual(refused.json()['error']['code'], 'SECOND_FACTOR_REQUIRED')
                self.enrol(browser, user)
                self.assertEqual(browser.client.get('/api/v1/me/').status_code, 200)

    @override_settings(BIO_STAFF_SECOND_FACTOR=True)
    def test_participants_are_not_asked(self):
        browser = Browser()
        self.assertNotIn('second_factor', browser.login('player', PASSWORD).json()['user'])
        self.assertEqual(browser.client.get('/api/v1/me/').status_code, 200)
        browser.refresh()
        self.assertEqual(browser.post('/api/v1/me/second-factor/', {'password': PASSWORD}).status_code, 403)

    def test_an_enrolled_account_needs_a_fresh_code_even_when_not_required(self):
        secret, backup = self.enrol(Browser(), self.admin)
        browser = Browser()
        asked = browser.login('boss', PASSWORD)
        self.assertEqual((asked.status_code, asked.json()['error']['code']), (401, 'SECOND_FACTOR_REQUIRED'))
        self.assertIsNone(browser.client.get('/api/v1/auth/session/').json()['user'])
        self.assertEqual(browser.login('boss', PASSWORD, code='000000').status_code, 401)
        # The code that confirmed the set-up cannot be used again.
        self.assertEqual(browser.login('boss', PASSWORD, code=app_code(secret, -1)).status_code, 401)
        code = app_code(secret)
        self.assertEqual(browser.login('boss', PASSWORD, code=code).status_code, 200)
        self.assertEqual(browser.client.get('/api/v1/users/').status_code, 200)
        self.assertLessEqual(browser.client.session.get_expiry_age(), settings.BIO_STAFF_SESSION_SECONDS)
        self.assertEqual(Browser().login('boss', PASSWORD, code=code).status_code, 401)

    def test_a_backup_code_works_once(self):
        _, backup = self.enrol(Browser(), self.admin)
        self.assertEqual(len(set(backup)), SF.BACKUP_CODES)
        self.assertNotIn(backup[0], json.dumps(SecondFactor.objects.get().backup_digests))
        self.assertEqual(Browser().login('boss', PASSWORD, code=backup[0].lower()).status_code, 200)
        self.assertEqual(Browser().login('boss', PASSWORD, code=backup[0]).status_code, 401)

    def test_replacing_or_resetting_the_code_ends_other_sessions_check(self):
        first = Browser()
        secret, _ = self.enrol(first, self.admin)
        second = Browser()
        self.assertEqual(second.login('boss', PASSWORD, code=app_code(secret)).status_code, 200)
        second.refresh()
        started = second.post('/api/v1/me/second-factor/', {'password': PASSWORD}).json()
        self.assertEqual(second.post('/api/v1/me/second-factor/confirm/',
                                     {'code': app_code(started['secret'])}).status_code, 200)
        self.assertEqual(first.client.get('/api/v1/users/').status_code, 403)
        self.assertEqual(second.client.get('/api/v1/users/').status_code, 200)
        call_command('reset_second_factor', 'boss', stdout=io.StringIO())
        self.assertEqual(second.client.get('/api/v1/users/').status_code, 401)
        self.assertFalse(SecondFactor.objects.exists())

    def test_wrong_codes_are_limited(self):
        self.enrol(Browser(), self.admin)
        browser = Browser()
        for _ in range(attempts.LIMIT):
            self.assertEqual(browser.login('boss', PASSWORD, code='000000').status_code, 401)
        self.assertEqual(browser.login('boss', PASSWORD, code='000000').status_code, 429)


    def test_every_browser_shares_one_limit_for_codes(self):
        """Each of these browsers is remembered before the code is set up, so each has its own sign-in limit."""
        known = [Browser() for _ in range(3)]
        for browser in known:
            self.assertEqual(browser.login('boss', PASSWORD).status_code, 200)
            browser.refresh()
            browser.post('/api/v1/auth/logout/', {})
            browser.refresh()
        secret, backup = self.enrol(Browser(), self.admin)
        answers = [known[n % 3].login('boss', PASSWORD, code='000000', REMOTE_ADDR=f'203.0.113.{n}').status_code
                   for n in range(attempts.LIMIT + 3)]
        self.assertEqual(answers, [401] * attempts.LIMIT + [429] * 3)
        for code in (app_code(secret), backup[0]):       # the right code does not get past the limit either
            self.assertEqual(Browser().login('boss', PASSWORD, code=code, REMOTE_ADDR='198.51.100.7').status_code, 429)
        LoginAttempt.objects.update(at=timezone.now() - attempts.WINDOW * 2)
        self.assertEqual(Browser().login('boss', PASSWORD, code=app_code(secret)).status_code, 200)


class KnownBrowser(TestCase):
    """SEC-011."""

    @classmethod
    def setUpTestData(cls):
        get_user_model().objects.create_user('owner@uni.edu', 'owner@uni.edu', PASSWORD)

    def test_somebody_guessing_cannot_lock_the_owner_out_of_a_known_browser(self):
        owner = Browser()
        self.assertEqual(owner.login('owner@uni.edu', PASSWORD, REMOTE_ADDR='198.51.100.1').status_code, 200)
        self.assertTrue(owner.client.cookies[attempts.DEVICE_COOKIE]['httponly'])
        owner.refresh()
        owner.post('/api/v1/auth/logout/', {})
        owner.refresh()
        attacker = Browser()
        for _ in range(attempts.LIMIT):
            attacker.login('owner@uni.edu', 'wrong', REMOTE_ADDR='203.0.113.9')
        self.assertEqual(Browser().login('owner@uni.edu', PASSWORD, REMOTE_ADDR='198.51.100.2').status_code, 429)
        self.assertEqual(owner.login('OWNER@uni.edu', PASSWORD, REMOTE_ADDR='203.0.113.9').status_code, 200)

    def test_a_known_browser_is_still_limited_and_the_mark_is_not_transferable(self):
        get_user_model().objects.create_user('other@uni.edu', 'other@uni.edu', PASSWORD)
        owner = Browser()
        owner.login('owner@uni.edu', PASSWORD)
        owner.refresh()
        for _ in range(attempts.LIMIT):
            self.assertEqual(owner.login('owner@uni.edu', 'wrong').status_code, 401)
        self.assertEqual(owner.login('owner@uni.edu', PASSWORD).status_code, 429)
        # The same cookie does nothing for another account, which shares the normal limits.
        stranger = Browser()
        for _ in range(attempts.LIMIT):
            stranger.login('other@uni.edu', 'wrong', REMOTE_ADDR='203.0.113.10')
        self.assertEqual(owner.login('other@uni.edu', PASSWORD, REMOTE_ADDR='203.0.113.11').status_code, 429)


class Timing(SimpleTestCase):
    """SEC-010 and SEC-013."""

    def test_account_email_is_handed_over_after_the_caller_continues(self):
        released, done = threading.Event(), threading.Event()

        def slow(**message):
            released.wait(5)
            done.set()

        with override_settings(BIO_BACKGROUND_DELIVERY=True), \
                mock.patch.object(delivery, 'import_string', return_value=slow):
            delivery.later('fixture.sender', email='a@uni.edu')
            self.assertFalse(done.is_set())
            released.set()
            self.assertTrue(done.wait(5))

    def test_readiness_is_probed_once_within_the_cache_time(self):
        with override_settings(BIO_READY_CACHE_SECONDS=60), mock.patch.dict(views._ready, {'until': 0.0}), \
                mock.patch.object(views, '_probe_ready', return_value=200) as probe:
            for _ in range(5):
                self.assertEqual(self.client.get('/api/v1/ready/').status_code, 200)
        self.assertEqual(probe.call_count, 1)
