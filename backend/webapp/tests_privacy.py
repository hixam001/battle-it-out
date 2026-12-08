# SPDX-License-Identifier: AGPL-3.0-only
"""What every readable route hands to every kind of account (BIO-410 / BIO-801, SRD-064).

`tests_permissions` checks who is let in. This sweep reads each GET route of that matrix as each account, for
both teams' records, and searches the bytes for values the account must never receive. A new route is classified
there and therefore swept here.
"""
from pathlib import Path

from django.conf import settings

from backend.notifications import notifications as N
from backend.registration import registration as G
from backend.submission_registry import registry as R
from backend.work_queue.tests.test_handlers import verdict
from . import tests as fixtures
from .models import Dispute
from .tests_permissions import ADMIN, ROUTES, TOURNAMENT_ADMIN, RouteFixture, operations

BOT_A = b'# PRIVATE-SOURCE-OF-TEAM-A\ndef turn():\n    pass\n'
BOT_B = b'# PRIVATE-SOURCE-OF-TEAM-B\ndef turn():\n    pass\n'
PLATFORM_ADMIN_ONLY = 'platform-admin-secrets'


class ResponsePrivacy(RouteFixture):
    def setUp(self):
        super().setUp()
        clock = lambda: self.rt.tournaments.store.snapshot()['tournaments']['cup']['deadlines']['submission'] - 100
        submissions = {}
        for user_id, team, source in (('roster-a', 'ta', BOT_A), ('roster-b', 'tb', BOT_B)):
            actor = G.actor_for(self.rt.registration, user_id)
            record = R.submit(self.rt.flow.registry, actor, team, 'cup', 'bot.py', source, idempotency_key='private',
                              deadline_at=clock() + 100, now=clock)
            R.record_verdict(self.rt.flow.registry, R.claim_check(self.rt.flow.registry, record['id']),
                             verdict(source))
            submissions[team] = record['id']
        # Team B's own records, so that captain A can ask for them by their real identifiers.
        N.notify(self.rt.notifications, 'announcement', 'cup', ['roster-b'],
                 {'headline': 'Matrix', 'message': 'PRIVATE-NOTICE-FOR-B'}, event_key='privacy')
        client = self.browser(self.b)
        opened = self.send(client, 'api/v1/tournaments/<str:tid>/disputes/', 'POST', {
            'series_id': '{series}', 'title': 'PRIVATE-DISPUTE-OF-B', 'description': 'PRIVATE-DISPUTE-TEXT-OF-B'})
        self.assertEqual(opened.status_code, 201, opened.content)
        dispute_a = Dispute.objects.exclude(pk=opened.json()['id']).get()
        Dispute.objects.filter(pk=dispute_a.pk).update(description='PRIVATE-DISPUTE-TEXT-OF-A')
        self.ids['sid'] = submissions['ta']
        self.ids_b = {**self.ids, 'team': 'tb', 'sid': submissions['tb'], 'did': opened.json()['id'],
                      'user_id': str(self.b.pk)}

        registration = self.rt.registration.store.snapshot()['tournaments']['cup']
        users = (self.a, self.b, self.org, self.admin, self.outsider, self.foreign)
        # Nobody may read these, through any route.
        self.never = {user.password for user in users} | {str(settings.BIO_DATA_DIR), str(Path.home())} | {
            code['code_hash'] for code in registration['codes'].values()}
        team_a = {'a@uni.edu', 'PRIVATE-SOURCE-OF-TEAM-A', 'PRIVATE-DISPUTE-TEXT-OF-A'}
        team_b = {'b@uni.edu', 'PRIVATE-SOURCE-OF-TEAM-B', 'PRIVATE-DISPUTE-TEXT-OF-B', 'PRIVATE-DISPUTE-OF-B'}
        inbox_a, inbox_b = {'Private to captain A.'}, {'PRIVATE-NOTICE-FOR-B'}
        admin_only = {'admin@example.org'}
        everything = team_a | team_b | inbox_a | inbox_b | admin_only
        self.accounts = {
            'anonymous': (None, everything),
            'outsider': (self.outsider, everything),
            'foreign organizer': (self.foreign, everything),
            'captain A': (self.a, team_b | inbox_b | admin_only | {'roster-b'}),
            'captain B': (self.b, team_a | inbox_a | admin_only | {'roster-a'}),
            'organizer': (self.org, inbox_a | inbox_b | admin_only),
            'admin': (self.admin, inbox_a | inbox_b),
        }

    def reads(self, session):
        """(label, status, body) of every GET route, for team A's records and then for team B's."""
        for route, method, body, access in operations():
            if method != 'GET':
                continue
            for owner, ids in (('A', self.ids), ('B', self.ids_b)):
                if owner == 'B' and '<' not in route:
                    continue
                response = self.send(session, route, method, body, ids=ids)
                content = b''.join(response.streaming_content) if response.streaming else response.content
                headers = ' '.join(f'{name}: {value}' for name, value in response.items())
                yield f'{route} ({owner})', access, response.status_code, content.decode('utf-8', 'replace'), headers

    def test_no_response_carries_another_scopes_private_data(self):
        seen = {}
        for label, (user, forbidden) in self.accounts.items():
            for route, access, status, text, headers in self.reads(self.browser(user)):
                if access in (ADMIN, TOURNAMENT_ADMIN) and label != 'admin':
                    self.assertGreaterEqual(status, 400, (label, route))
                for secret in forbidden | self.never:
                    with self.subTest(account=label, route=route, secret=secret[:40]):
                        self.assertNotIn(secret, text)
                        self.assertNotIn(secret, headers)
                if status == 200:
                    seen.setdefault(label, []).append(text)

        # The sweep means something only if the owners of these values do receive them.
        for label, values in (
            ('captain A', ('PRIVATE-SOURCE-OF-TEAM-A', 'PRIVATE-DISPUTE-TEXT-OF-A', 'Private to captain A.')),
            ('captain B', ('PRIVATE-SOURCE-OF-TEAM-B', 'PRIVATE-DISPUTE-TEXT-OF-B', 'PRIVATE-NOTICE-FOR-B')),
            ('organizer', ('a@uni.edu', 'b@uni.edu', 'PRIVATE-SOURCE-OF-TEAM-B')),
            ('admin', ('admin@example.org', 'PRIVATE-DISPUTE-TEXT-OF-A')),
        ):
            for value in values:
                with self.subTest(account=label, receives=value):
                    self.assertTrue(any(value in text for text in seen[label]))

    def test_every_read_route_is_swept(self):
        swept = {route.rsplit(' ', 1)[0] for route, *_ in self.reads(self.browser(self.admin))}
        self.assertEqual(swept, {route for route, method, _, _ in operations() if method == 'GET'})
        self.assertGreater(len(swept), 30)
        self.assertTrue(set(swept) <= set(ROUTES))
