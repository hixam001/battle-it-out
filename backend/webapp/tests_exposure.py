# SPDX-License-Identifier: AGPL-3.0-only
"""What addresses and API answers may expose (BIO-812, docs/SECURITY_AND_SEO_PLAN.md section 8).

The routes and accounts are those of the permission matrix, so a new route is covered here as soon as it is
classified there. Each class names the numbered rule of the plan that it checks.
"""
import ast
import json
import re
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import Client, SimpleTestCase, override_settings

from .models import AuditEvent
from .tests_permissions import (
    METHODS, PUBLIC, RECIPIENT, ROUTES, TEAM, RouteFixture, detail, operations,
)
from .urls import urlpatterns

WEBAPP = Path(__file__).resolve().parent
ROOT = WEBAPP.parents[1]
# Record identifiers and counters only. A new name needs a decision that it is not personal or secret.
PATH_PARAMETERS = {'tid', 'team', 'sid', 'mid', 'aid', 'entry_id', 'code_id', 'did', 'nid', 'target',
                   'round_number', 'user_id'}
QUERY_PARAMETERS = {'limit', 'offset', 'attempt', 'include_revoked', 'tournament_id', 'unread_only'}
# Reads that are written to the audit log on purpose.
AUDITED_READS = {'submission.source_read', 'submission_history_read', 'submission_validation_read'}
LIBRARY_AUDITED_READS = {'download'}


def sources():
    for path in sorted(WEBAPP.rglob('*.py')):
        if not path.name.startswith('tests') and 'migrations' not in path.parts:
            yield path, ast.parse(path.read_text(encoding='utf-8'))


def query_names(tree):
    """Query parameter names a module's request handlers read or accept."""
    def reads_query(node):
        return any(isinstance(item, ast.Attribute) and item.attr == 'query_params' for item in ast.walk(node))

    for function in ast.walk(tree):
        if not isinstance(function, ast.FunctionDef) or not reads_query(function):
            continue
        for node in ast.walk(function):
            names = []
            if isinstance(node, ast.Set):  # the allowed set that the others are rejected against
                names = node.elts
            elif isinstance(node, ast.Subscript) and ast.unparse(node.value) == 'query':
                names = [node.slice]
            elif isinstance(node, ast.Call) and ast.unparse(node.func) in ('query.get', 'query.getlist'):
                names = node.args[:1]
            elif isinstance(node, ast.Call) and ast.unparse(node.func) in ('number', 'integer'):
                names = node.args[1:2] if ast.unparse(node.args[0]) == 'query' else node.args[:1]
            yield from (item.value for item in names if isinstance(item, ast.Constant) and isinstance(item.value, str))


class Addresses(SimpleTestCase):
    """Rule 1: no password, code, token, email, name or secret in a path or query string."""

    def test_path_parameters_are_record_identifiers(self):
        found = {name for pattern in urlpatterns for name in re.findall(r'<(?:\w+:)?(\w+)>', str(pattern.pattern))}
        self.assertEqual(found, PATH_PARAMETERS)

    def test_query_parameters_are_paging_and_filters(self):
        found = set()
        for path, tree in sources():
            self.assertNotIn('request.GET', ast.unparse(tree), f'{path.name}: use request.query_params')
            found.update(query_names(tree))
        self.assertEqual(found, QUERY_PARAMETERS)

    def test_account_links_keep_their_token_after_the_hash(self):
        links = []
        for path, tree in sources():
            links += re.findall(r"['\"{][^'\"]*[?#&]token=", ast.unparse(tree))
        self.assertTrue(links)
        for link in links:
            with self.subTest(link):
                self.assertIn('#token=', link)

    def test_the_website_puts_no_credential_in_a_query_string(self):
        for path in sorted((ROOT / 'frontend/src').glob('*.ts*')):
            text = path.read_text(encoding='utf-8')
            for name in re.findall(r'[?&]([a-z_]+)=\$\{', text):
                with self.subTest(file=path.name, name=name):
                    self.assertIn(name, QUERY_PARAMETERS | {'tournament'})


def take_audit(value, found):
    """Remove every library `audit` list from a snapshot, collecting its entries."""
    if isinstance(value, dict):
        entries = value.pop('audit', None)
        if isinstance(entries, list):
            found.extend(json.dumps(entry, sort_keys=True) for entry in entries)
        for item in value.values():
            take_audit(item, found)
    elif isinstance(value, list):
        for item in value:
            take_audit(item, found)


class ReadsChangeNothing(RouteFixture):
    """Rule 2: GET and HEAD never change data. An audit entry that records a read is the exception."""

    def records(self):
        snapshot = json.loads(self.stored())
        snapshot['database'].pop(1)  # AuditEvent, compared separately
        library = []
        take_audit(snapshot, library)
        return snapshot, library

    def test_reading_every_route_leaves_the_records_alone(self):
        for label, user in (('anonymous', None), ('captain', self.a), ('organizer', self.org),
                            ('admin', self.admin)):
            session = self.browser(user)
            before, library = self.records()
            audited = set(AuditEvent.objects.values_list('pk', flat=True))
            for route, method, body, _ in operations():
                if method == 'GET':
                    self.send(session, route, method, body)
                    session[0].head(self.path(route, self.ids))
            after, library_after = self.records()
            added = AuditEvent.objects.exclude(pk__in=audited)
            with self.subTest(account=label):
                self.assertEqual(after, before)
                self.assertLessEqual(set(added.values_list('action', flat=True)), AUDITED_READS)
                new_entries = {json.loads(entry)['action'] for entry in set(library_after) - set(library)}
                self.assertLessEqual(new_entries, LIBRARY_AUDITED_READS)
                self.assertLessEqual(set(library), set(library_after), 'a read removed audit history')


class MissingAndForeignLookAlike(RouteFixture):
    """Rules 3 and 7: a record that exists but is not yours answers like one that does not exist, so knowing or
    guessing an identifier (team keys come from team names, account numbers count up) gives nothing."""

    def test_another_team_in_the_same_tournament(self):
        session = self.browser(self.b)
        absent_records = {**self.missing, 'tid': self.ids['tid']}
        before = self.stored()
        checked = 0
        for route, method, body, access in operations():
            own = route in ('api/v1/notifications/', 'api/v1/me/notification-preferences/')
            if access not in (TEAM, RECIPIENT) or own:
                continue
            with self.subTest(route=route, method=method):
                hidden = self.send(session, route, method, body)
                absent = self.send(session, route, method, body, ids=absent_records)
                self.assertIn(hidden.status_code, (403, 404), detail(hidden))
                self.assertEqual(self.answer(hidden), self.answer(absent))
                checked += 1
        self.assertGreater(checked, 5)
        self.assertEqual(self.stored(), before)


class Methods(RouteFixture):
    """Rule 4: a route accepts only the methods it needs. Rule 5: OPTIONS describes nothing."""

    def test_every_other_method_is_refused(self):
        session = self.browser(self.admin)
        accepted = {}
        for route, method, _, _ in operations():
            accepted.setdefault(route, set()).add(method)
        before = self.stored()
        for route in ROUTES:
            for method in sorted(set(METHODS) - accepted[route]):
                with self.subTest(route=route, method=method):
                    response = self.send(session, route, method, {})
                    if method == 'GET' and response.status_code == 200:
                        self.fail(f'{route} answers GET but the matrix does not list it')
                    self.assertEqual(response.status_code, 405, detail(response))
        self.assertEqual(self.stored(), before)

    def test_options_gives_no_description(self):
        for label, user in (('anonymous', None), ('admin', self.admin)):
            browser, token = self.browser(user)
            for route, (access, _) in ROUTES.items():
                with self.subTest(account=label, route=route):
                    response = browser.options(self.path(route, self.ids), HTTP_X_CSRFTOKEN=token)
                    allowed = (405,) if user or access == PUBLIC else (401, 405)
                    self.assertIn(response.status_code, allowed, detail(response))
                    self.assertNotIn('description', response.json().get('error', response.json()))


class NothingExtra(RouteFixture):
    """Rule 5: no browsable API, schema or documentation, and errors carry no internal details."""

    def test_there_is_no_schema_documentation_or_admin_site(self):
        browser, _ = self.browser(self.admin)
        for path in ('/', '/admin/', '/api/', '/api/v1/', '/api/schema/', '/api/v1/schema/', '/api/docs/',
                     '/api/v1/docs/', '/swagger/', '/openapi.json', '/static/rest_framework/'):
            with self.subTest(path):
                self.assertEqual(browser.get(path).status_code, 404)
        self.assertNotIn('django.contrib.admin', settings.INSTALLED_APPS)

    @override_settings(DEBUG=False)
    def test_an_unknown_address_does_not_list_the_routes(self):
        content = Client().get('/no-such-page').content.decode()
        self.assertNotIn('api/v1', content)

    def test_asking_for_html_gets_no_browsable_page(self):
        browser, _ = self.browser(self.admin)
        response = browser.get('/api/v1/tournaments/', HTTP_ACCEPT='text/html')
        self.assertEqual(response.status_code, 406)
        self.assertEqual(response['Content-Type'], 'application/json')

    def test_an_unexpected_failure_says_nothing_about_itself(self):
        browser, _ = self.browser(self.admin)
        browser.raise_request_exception = False
        with patch('backend.webapp.roles.require_admin', side_effect=RuntimeError('INTERNAL-DETAIL /etc/secret')):
            response = browser.get('/api/v1/users/')
        self.assertEqual(response.status_code, 500)
        self.assertEqual(set(response.json()['error']), {'code', 'message', 'details', 'request_id'})
        self.assertNotIn('INTERNAL-DETAIL', response.content.decode())
        self.assertNotIn('Traceback', response.content.decode())


class Referrers(RouteFixture):
    """Rule 6: pages and answers send no full address to other sites."""

    def test_api_answers_and_the_website_limit_the_referrer(self):
        browser, _ = self.browser(self.admin)
        for path in ('/api/v1/auth/session/', '/api/v1/tournaments/', '/api/v1/tournaments/missing/'):
            with self.subTest(path):
                self.assertEqual(browser.get(path)['Referrer-Policy'], 'same-origin')
        page = (ROOT / 'frontend/index.html').read_text(encoding='utf-8')
        self.assertIn('<meta name="referrer" content="same-origin" />', page)
