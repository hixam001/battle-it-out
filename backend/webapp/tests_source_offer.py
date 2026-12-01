# SPDX-License-Identifier: AGPL-3.0-only
"""The AGPL source offer to network users (BIO-701, CN-170)."""
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase, override_settings

from .settings import source_url


class SourceAddress(SimpleTestCase):
    def test_only_a_plain_web_address_is_accepted(self):
        for value in ('https://example.org/source', 'http://example.org:8080/tag/v1?x=1'):
            self.assertEqual(source_url(value), value)
        for value in (None, ''):
            self.assertIsNone(source_url(value))
        for value in ('javascript:alert(1)', 'ftp://example.org/x', 'example.org/source', 'https://',
                      'https://user:secret@example.org/', 'https://example.org/a b', 'https://example.org/\n',
                      'https://example.org/' + 'x' * 500):
            with self.subTest(value=value[:60]), self.assertRaises(ImproperlyConfigured):
                source_url(value)


class SourceOffer(TestCase):
    def test_every_visitor_receives_the_configured_address(self):
        self.assertIsNone(self.client.get('/api/v1/auth/session/').json()['source_url'])
        with override_settings(BIO_SOURCE_URL='https://example.org/source'):
            self.assertEqual(self.client.get('/api/v1/auth/session/').json()['source_url'],
                             'https://example.org/source')
