# SPDX-License-Identifier: AGPL-3.0-only
"""No API write accepts text a store cannot keep or a response cannot encode (BIO-801)."""
from rest_framework.parsers import FormParser, MultiPartParser

from . import tests_permissions as M
from .json_input import SafeJSONParser
from .roster import RosterJSONParser
from .urls import urlpatterns

UNSTORABLE = {'nul': 'Ab\x00cd', 'high surrogate': 'Ab\ud800cd', 'low surrogate': 'Ab\udfffcd'}


def string_paths(value, path=()):
    if isinstance(value, str):
        yield path
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from string_paths(item, (*path, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from string_paths(item, (*path, index))


def replaced(value, path, text):
    if not path:
        return text
    copy = dict(value) if isinstance(value, dict) else list(value)
    copy[path[0]] = replaced(copy[path[0]], path[1:], text)
    return copy


class UnstorableText(M.RouteFixture):
    def test_every_json_write_refuses_unstorable_text_and_stores_nothing(self):
        before = self.stored()
        checked = 0
        for label, user in (('admin', self.admin), ('organizer', self.org), ('captain', self.a), ('anonymous', None)):
            session = self.browser(user)
            for route, method, body, _ in M.operations():
                if method == 'GET' or not isinstance(body, dict):
                    continue
                for path in string_paths(body):
                    for name, text in UNSTORABLE.items():
                        with self.subTest(account=label, route=route, method=method, path=path, text=name):
                            response = self.send(session, route, method, replaced(body, path, text))
                            self.assertIn(response.status_code, (400, 401, 403, 404), M.detail(response))
                            checked += 1
        self.assertGreater(checked, 100)
        self.assertEqual(self.stored(), before)

    def test_unstorable_keys_and_deep_nesting_are_refused(self):
        session = self.browser(self.admin)
        before = self.stored()
        deep = '[' * 100_000 + ']' * 100_000
        for route, body in (('api/v1/tournaments/', {'name': 'Matrix', 'Ab\ud800': 'x'}),
                            ('api/v1/auth/login/', {'username': 'admin', 'password': 'x', 'Ab\x00': 'x'})):
            with self.subTest(route=route):
                self.assertEqual(self.send(session, route, 'POST', body).status_code, 400)
        for route in ('api/v1/tournaments/', 'api/v1/auth/login/', 'api/v1/auth/register/',
                      M.T + 'roster/import/'):
            with self.subTest(route=route):
                browser, token = session
                response = browser.generic('POST', self.path(route, self.ids), deep, content_type='application/json',
                                           HTTP_X_CSRFTOKEN=token, HTTP_IDEMPOTENCY_KEY='matrix-deep')
                self.assertEqual(response.status_code, 400, M.detail(response))
        self.assertEqual(self.stored(), before)

    def test_a_form_encoded_nul_is_refused_by_the_text_check(self):
        session = self.browser(self.a)
        before = self.stored()
        browser, token = session
        response = browser.post(self.path(M.T + 'disputes/', self.ids), {
            'series_id': self.series, 'title': 'Ab\x00cd', 'description': 'Fixture'},
            HTTP_X_CSRFTOKEN=token, HTTP_IDEMPOTENCY_KEY='matrix-form')
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(self.stored(), before)

    def test_paired_surrogates_stay_ordinary_text(self):
        session = self.browser(self.admin)
        body = {**M.ROUTES['api/v1/tournaments/'][1]['POST'], 'name': 'Matrix \U0001F600'}
        # The test client sends the emoji as the escaped pair a browser may also send.
        created = self.send(session, 'api/v1/tournaments/', 'POST', body)
        self.assertEqual(created.status_code, 201, created.content)
        listing = self.send(session, 'api/v1/tournaments/', 'GET', None)
        self.assertIn('Matrix \U0001F600', [item['name'] for item in listing.json()['items']])

    def test_every_api_view_uses_a_parser_that_checks_its_text(self):
        # Form encodings cannot spell a surrogate. Views check each text field for NUL, and the upload and roster
        # libraries validate what a multipart file carries.
        allowed = {SafeJSONParser, RosterJSONParser, FormParser, MultiPartParser}
        for pattern in urlpatterns:
            view = getattr(pattern.callback, 'cls', None)
            if view is None:
                continue  # plain Django views read JSON through `storable`
            with self.subTest(route=str(pattern.pattern)):
                self.assertLessEqual(set(view.parser_classes), allowed)
