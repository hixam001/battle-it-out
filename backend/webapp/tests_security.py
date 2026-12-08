# SPDX-License-Identifier: AGPL-3.0-only
"""Regression tests for the application security audit (docs/security/SECURITY_FINDINGS.md)."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ImproperlyConfigured
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings

from backend.work_queue import jobs as J

from . import attempts, network
from . import tests as fixtures
from .models import Dispute, LoginAttempt, Receipt
from .settings import trusted_proxies

ROOT = Path(__file__).resolve().parents[2]


class Browser:
    """A real browser session: CSRF enforced."""

    def __init__(self):
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/api/v1/auth/session/').json()['csrf']

    def login(self, username, password, **extra):
        return self.client.post('/api/v1/auth/login/', json.dumps({'username': username, 'password': password}),
                                content_type='application/json', HTTP_X_CSRFTOKEN=self.csrf, **extra)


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
