# SPDX-License-Identifier: AGPL-3.0-only
"""Role-by-route permission matrix over every API route (BIO-410, TC-07).

Every route in `urls.py` must be classified here, so a new route fails this suite until somebody decides who may
use it. Requests use real sessions and CSRF against PostgreSQL and the real library stores.
"""
import json
import uuid

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase

from backend.notifications import notifications as N
from backend.registration import registration as G
from . import tests as fixtures
from .models import (
    AccountVerification, AuditEvent, Dispute, DisputeEvent, Identity, OrganizerAssignment, Receipt, TournamentAccess,
    UserAccess,
)
from .urls import urlpatterns

METHODS = ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')
UNSAFE = ('POST', 'PUT', 'PATCH', 'DELETE')
PASSWORD = 'test-fixture-passphrase'

# Who may reach a route at all. Handlers narrow this further (team membership, captaincy, CSRF, state).
PUBLIC = 'public'          # no session needed
SESSION = 'session'        # any signed-in account, about itself
ADMIN = 'admin'            # platform Admin only
MEMBER = 'member'          # tournament members and staff
STAFF = 'staff'            # Admin or the assigned Organizer
TOURNAMENT_ADMIN = 'tournament-admin'  # Admin only, addressed through a tournament
TEAM = 'team'              # one team's members and tournament staff
RECIPIENT = 'recipient'    # a linked participant's own inbox
ORGANIZER = 'organizer'    # accounts with the Organizer role
PARTICIPANT = 'participant'  # participant accounts, about themselves
STAFF_ACCOUNT = 'staff-account'  # Admin or Organizer accounts, about themselves

CONFIRM = {'confirm': True, 'reason': 'Matrix fixture'}
ACCESS = {**CONFIRM, 'expected_version': 1}
RECOVERY = {**CONFIRM, 'incident_id': 'a' * 32}
VERSION = {'expected_version': 1}

T = 'api/v1/tournaments/<str:tid>/'
# route: (access, {method: JSON body, or None for a request without one})
ROUTES = {
    'api/v1/health/': (PUBLIC, {'GET': None}),
    'api/v1/ready/': (PUBLIC, {'GET': None}),
    'api/v1/auth/session/': (PUBLIC, {'GET': None}),
    'api/v1/auth/login/': (PUBLIC, {'POST': {'username': 'nobody', 'password': 'wrong'}}),
    'api/v1/auth/logout/': (SESSION, {'POST': {}}),
    'api/v1/auth/register/': (PUBLIC, {'POST': {
        'tournament_id': 'cup', 'email': 'nobody@uni.edu', 'invitation_code': 'x', 'password': PASSWORD}}),
    'api/v1/auth/verify-email/': (PUBLIC, {'POST': {'token': 'x', 'password': PASSWORD}}),
    'api/v1/auth/verify-email/resend/': (PUBLIC, {'POST': {'email': 'nobody@uni.edu'}}),
    'api/v1/auth/password-reset/': (PUBLIC, {'POST': {'email': 'nobody@uni.edu'}}),
    'api/v1/auth/password-reset/confirm/': (PUBLIC, {'POST': {'token': 'x', 'password': PASSWORD}}),
    'api/v1/me/': (SESSION, {'GET': None}),
    'api/v1/me/password/': (SESSION, {'POST': {'current_password': 'wrong', 'new_password': PASSWORD}}),
    'api/v1/me/second-factor/': (SESSION, {'GET': None}),
    'api/v1/me/second-factor/confirm/': (STAFF_ACCOUNT, {'POST': {'code': '000000'}}),
    'api/v1/roles/': (ADMIN, {'GET': None}),
    'api/v1/users/': (ADMIN, {'GET': None}),
    'api/v1/users/<str:user_id>/': (ADMIN, {'GET': None}),
    'api/v1/users/<str:user_id>/roles/': (ADMIN, {'PUT': {
        **VERSION, 'roles': ['ORGANIZER'], 'reason': 'Matrix fixture', 'confirm': True}}),
    'api/v1/users/<str:user_id>/status/': (ADMIN, {'PUT': {
        **VERSION, 'status': 'suspended', 'reason': 'Matrix fixture', 'confirm': True}}),
    'api/v1/me/deletion-request/': (PARTICIPANT, {'GET': None, 'POST': {'confirm': True}, 'DELETE': {}}),
    'api/v1/dependencies/': (PUBLIC, {'GET': None}),
    'api/v1/tournaments/': (SESSION, {'GET': None, 'POST': {
        'name': 'Matrix', 'description': '', 'registration_deadline': '2099-01-01T00:00:00Z',
        'submission_deadline': '2099-01-02T00:00:00Z'}}),
    'api/v1/organizer/approval-notices/': (ORGANIZER, {'GET': None}),
    'api/v1/staff/notifications/': (STAFF, {'GET': None}),
    T: (MEMBER, {'GET': None}),
    T + 'organizer-assignments/': (STAFF, {'GET': None}),
    T + 'organizer-assignments/<str:aid>/': (TOURNAMENT_ADMIN, {'DELETE': ACCESS}),
    T + 'submit-for-approval/': (STAFF, {'POST': VERSION}),
    T + 'approve/': (TOURNAMENT_ADMIN, {'POST': {**VERSION, 'confirm': True}}),
    T + 'deletion-preview/': (TOURNAMENT_ADMIN, {'GET': None}),
    T + 'reject/': (TOURNAMENT_ADMIN, {'POST': {**VERSION, 'reason': 'Matrix fixture'}}),
    T + 'open-registration/': (STAFF, {'POST': VERSION}),
    'api/v1/admin/operations/': (ADMIN, {'GET': None}),
    'api/v1/admin/operations/matches/<str:target>/resume/': (ADMIN, {'POST': RECOVERY}),
    'api/v1/admin/operations/jobs/<str:target>/revive/': (ADMIN, {'POST': RECOVERY}),
    'api/v1/admin/operations/incidents/<str:target>/close/': (ADMIN, {'POST': CONFIRM}),
    'api/v1/admin/audit-logs/': (ADMIN, {'GET': None}),
    'api/v1/admin/organizers/': (ADMIN, {'GET': None}),
    'api/v1/matches/<str:mid>/replay/': (MEMBER, {'GET': None}),
    'api/v1/matches/<str:mid>/replay-status/': (MEMBER, {'GET': None}),
    'api/v1/matches/<str:mid>/logs/': (MEMBER, {'GET': None}),
    'api/v1/matches/<str:mid>/': (MEMBER, {'GET': None}),
    'api/v1/notifications/': (RECIPIENT, {'GET': None}),
    'api/v1/notifications/<str:nid>/': (RECIPIENT, {'PATCH': {'read': True}}),
    'api/v1/me/notification-preferences/': (RECIPIENT, {'GET': None, 'PATCH': {'email_enabled': False}}),
    T + 'announcements/': (STAFF, {'POST': {'headline': 'Matrix', 'message': 'Fixture'}}),
    T + 'analytics/': (MEMBER, {'GET': None}),
    T + 'analytics.csv': (MEMBER, {'GET': None}),
    T + 'live/': (MEMBER, {'GET': None}),
    T + 'teams/<str:team>/': (TEAM, {'GET': None}),
    T + 'teams/<str:team>/restore/': (TOURNAMENT_ADMIN, {'POST': CONFIRM}),
    T + 'teams/<str:team>/submissions/': (TEAM, {'GET': None, 'POST': 'upload'}),
    T + 'submissions/<str:sid>/download/': (TEAM, {'GET': None}),
    T + 'submissions/<str:sid>/validation/': (TEAM, {'GET': None}),
    T + 'archive/': (STAFF, {'POST': {'confirm': True}}),
    T + 'extend-deadline/': (TOURNAMENT_ADMIN, {'POST': {
        **CONFIRM, 'deadline_type': 'submission', 'new_deadline': '2099-01-01T00:00:00Z'}}),
    T + 'emergency-override/': (TOURNAMENT_ADMIN, {'POST': {**CONFIRM, 'setting': 'name', 'value': 'Matrix'}}),
    T + 'audit-logs/': (MEMBER, {'GET': None}),
    T + 'roster/': (STAFF, {'GET': None}),
    T + 'roster/import/': (STAFF, {'POST': {'rows': [{
        'email': 'matrix@uni.edu', 'team_key': 'matrix', 'team_name': 'Matrix', 'member_number': 1,
        'role': 'captain'}]}}),
    T + 'roster/spreadsheet/': (STAFF, {'POST': 'sheet'}),
    T + 'roster/report/': (STAFF, {'GET': None}),
    T + 'roster/<str:entry_id>/': (STAFF, {'PATCH': {**VERSION, 'member_number': 9}}),
    T + 'invitation-codes/': (STAFF, {'GET': None, 'POST': {'roster_entry_ids': ['matrix']}}),
    T + 'invitation-codes/<str:code_id>/revoke/': (TOURNAMENT_ADMIN, {'POST': CONFIRM}),
    T + 'invitation-codes/<str:code_id>/replace/': (TOURNAMENT_ADMIN, {'POST': CONFIRM}),
    T + 'disputes/': (MEMBER, {'GET': None, 'POST': {
        'series_id': '{series}', 'title': 'Matrix', 'description': 'Fixture'}}),
    T + 'disputes/<uuid:did>/': (TEAM, {'GET': None, 'POST': {**VERSION, 'message': 'Matrix'}}),
    T + 'dispute-notices/': (MEMBER, {'GET': None}),
    T + 'bracket/': (MEMBER, {'GET': None}),
    T + 'bracket/generate/': (STAFF, {'POST': {'confirm': True}}),
    T + 'qualification-draw/': (MEMBER, {'GET': None, 'POST': {'teams': ['ta', 'tb'], 'slots': 1, 'confirm': True}}),
    T + 'map-pool/': (STAFF, {'GET': None, 'PUT': {**VERSION, 'map_pool_id': 'pool'}}),
    T + 'rounds/<int:round_number>/start/': (STAFF, {'POST': {'confirm': True, 'idempotency_key': 'matrix'}}),
}
# Methods that need a wider role than the route's other methods.
METHOD_ACCESS = {
    ('api/v1/me/second-factor/', 'POST'): STAFF_ACCOUNT,
    (T, 'PATCH'): STAFF,
    (T, 'DELETE'): TOURNAMENT_ADMIN,
    (T + 'organizer-assignments/', 'POST'): TOURNAMENT_ADMIN,
    (T + 'qualification-draw/', 'POST'): STAFF,
    (T + 'teams/<str:team>/', 'DELETE'): STAFF,
}
EXTRA_METHODS = {
    'api/v1/me/second-factor/': {'POST': {'password': 'wrong'}},
    T: {'PATCH': {**VERSION, 'description': 'Matrix'}, 'DELETE': CONFIRM},
    T + 'organizer-assignments/': {'POST': {**ACCESS, 'organizer_user_id': '{organizer}'}},
    T + 'teams/<str:team>/': {'DELETE': CONFIRM},
}


def detail(response):
    """A failure message; streamed downloads have no `content`."""
    return getattr(response, 'content', response)


def operations():
    for route, (access, methods) in ROUTES.items():
        for method, body in {**methods, **EXTRA_METHODS.get(route, {})}.items():
            yield route, method, body, METHOD_ACCESS.get((route, method), access)


class RouteFixture(TestCase):
    """One seeded tournament, an account of each kind and a way to call any route in `ROUTES`."""

    @classmethod
    def setUpTestData(cls):
        fixtures.FeatureAPI.setUpTestData.__func__(cls)
        users = get_user_model().objects
        cls.foreign = users.create_user('foreign-organizer', password=PASSWORD)
        Identity.objects.create(user=cls.foreign, role='organizer')
        OrganizerAssignment.objects.create(user=cls.foreign, tournament_id='other')

    def setUp(self):
        fixture = fixtures.FeatureAPI()
        fixture.a = self.a
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.rt = fixture.rt
        fixture.make_cup('other', fixture.now + 2000, fixture.now + 3000)
        dispute = fixture.open()
        registry = self.rt.flow.registry.store.snapshot()['submissions']
        roster = self.rt.registration.store.snapshot()['tournaments']['cup']
        series = self.rt.flow.store.snapshot()['series'][fixture.sid]
        N.notify(self.rt.notifications, 'announcement', 'cup', ['roster-a'],
                 {'headline': 'Matrix', 'message': 'Private to captain A.'}, event_key='matrix')
        notice = N.list_notifications(self.rt.notifications, fixtures.R.Actor('roster-a', 'participant'))
        self.series = fixture.sid
        self.ids = {
            'tid': 'cup',
            'team': 'ta',
            'sid': next(key for key, item in registry.items() if item['team_id'] == 'ta'),
            'mid': series['games'][0]['match_id'],
            'aid': str(OrganizerAssignment.objects.get(user=self.org, tournament_id='cup').pk),
            'entry_id': next(iter(roster['entries'])),
            'code_id': next(iter(roster['codes'])),
            'did': dispute['id'],
            'nid': notice['items'][0]['id'],
            'target': 'missing-target',
            'round_number': 1,
            'user_id': str(self.outsider.pk),
        }
        self.missing = {
            'tid': 'missing', 'team': 'missing', 'sid': 'missing', 'mid': 'm-missing', 'aid': '999999',
            'entry_id': 'e-missing', 'code_id': 'c-missing', 'did': str(uuid.UUID(int=1)), 'nid': 'n-missing',
            'target': 'missing-target', 'round_number': 1, 'user_id': '999999',
        }

    def browser(self, user):
        browser = Client(enforce_csrf_checks=True)
        if user is not None:
            browser.force_login(user)
        token = browser.get('/api/v1/auth/session/').json()['csrf']
        return browser, token

    def path(self, route, ids):
        for name, value in ids.items():
            for converter in ('str', 'int', 'uuid'):
                route = route.replace(f'<{converter}:{name}>', str(value))
        self.assertNotIn('<', route)
        return '/' + route

    def send(self, session, route, method, body, *, ids=None, csrf=True):
        browser, token = session
        headers = {'HTTP_IDEMPOTENCY_KEY': 'matrix-' + uuid.uuid4().hex}
        if csrf:
            headers['HTTP_X_CSRFTOKEN'] = token
        path = self.path(route, ids or self.ids)
        if method == 'GET':
            return browser.get(path, **headers)
        if body == 'upload':
            upload = SimpleUploadedFile('bot.py', fixtures.BOT)
            return browser.post(path, {'file': upload}, **headers)
        if body == 'sheet':
            upload = SimpleUploadedFile('form.csv', b'Team name,Captain email\nMatrix,matrix@uni.edu\n')
            return browser.post(path, {'file': upload, 'apply': 'true'}, **headers)
        text = json.dumps(body if body is not None else {})
        text = text.replace('{series}', self.series).replace('{organizer}', str(self.foreign.pk))
        return browser.generic(method, path, text, content_type='application/json', **headers)

    @staticmethod
    def answer(response):
        if response.status_code < 400:
            return response.status_code, None, None
        error = response.json()['error']
        return response.status_code, error['code'], error['message']

    def stored(self):
        """Everything a refused request must leave alone."""
        registration = self.rt.registration.store.snapshot()
        registration.pop('attempts')
        return json.dumps({
            'tournaments': self.rt.tournaments.store.snapshot(),
            'registration': registration,
            'submissions': self.rt.flow.registry.store.snapshot(),
            'matches': self.rt.flow.store.snapshot(),
            'queue': self.rt.flow.queue.store.snapshot(),
            'notifications': self.rt.notifications.store.snapshot(),
            'replays': self.rt.vault.index.snapshot(),
            'database': [list(model.objects.order_by('pk').values()) for model in (
                AccountVerification, AuditEvent, Dispute, DisputeEvent, Identity, OrganizerAssignment, Receipt,
                TournamentAccess, UserAccess)],
        }, sort_keys=True, default=str)


class PermissionMatrix(RouteFixture):
    def refused(self, user, allowed_access, *, label):
        """Every operation outside `allowed_access` must refuse this account without changing anything."""
        session = self.browser(user)
        before = self.stored()
        checked = 0
        for route, method, body, access in operations():
            if access in allowed_access:
                continue
            with self.subTest(account=label, route=route, method=method):
                response = self.send(session, route, method, body)
                self.assertIn(response.status_code, (403, 404), detail(response))
                checked += 1
        self.assertGreater(checked, 0)
        self.assertEqual(self.stored(), before)

    def test_every_route_is_classified(self):
        self.assertEqual({str(pattern.pattern) for pattern in urlpatterns}, set(ROUTES))

    def test_anonymous_requests_reach_only_public_routes(self):
        session = self.browser(None)
        before = self.stored()
        for route, (access, _) in ROUTES.items():
            if access == PUBLIC:
                continue
            for method in METHODS:
                with self.subTest(route=route, method=method):
                    response = self.send(session, route, method, {})
                    self.assertEqual(response.status_code, 401, detail(response))
        self.assertEqual(self.stored(), before)

    def test_signed_in_writes_need_a_csrf_token(self):
        session = self.browser(self.admin)
        before = self.stored()
        for route, method, body, _ in operations():
            if method not in UNSAFE:
                continue
            with self.subTest(route=route, method=method):
                response = self.send(session, route, method, body, csrf=False)
                self.assertEqual(response.status_code, 403, detail(response))
                self.assertIn('CSRF', response.json()['error']['message'])
        self.assertEqual(self.stored(), before)

    def test_unrelated_accounts_cannot_tell_a_hidden_tournament_from_a_missing_one(self):
        for label, user in (('outsider', self.outsider), ('foreign organizer', self.foreign)):
            session = self.browser(user)
            before = self.stored()
            for route, method, body, access in operations():
                if '<' not in route:
                    continue
                with self.subTest(account=label, route=route, method=method):
                    hidden = self.send(session, route, method, body)
                    absent = self.send(session, route, method, body, ids=self.missing)
                    self.assertIn(hidden.status_code, (403, 404), hidden.content)
                    self.assertEqual(self.answer(hidden), self.answer(absent))
            self.assertEqual(self.stored(), before)

    def test_unrelated_accounts_are_refused_everything_beyond_their_own_account(self):
        self.refused(self.outsider, {PUBLIC, SESSION, PARTICIPANT}, label='outsider')
        session = self.browser(self.outsider)
        self.assertEqual(self.send(session, 'api/v1/tournaments/', 'GET', None).json()['items'], [])

    def test_team_members_are_refused_staff_and_admin_operations(self):
        self.refused(self.a, {PUBLIC, SESSION, PARTICIPANT, MEMBER, TEAM, RECIPIENT}, label='captain')
        response = self.send(self.browser(self.a), 'api/v1/tournaments/', 'POST', ROUTES['api/v1/tournaments/'][1]['POST'])
        self.assertEqual(response.status_code, 403, detail(response))

    def test_assigned_organizers_are_refused_admin_operations_and_personal_inboxes(self):
        self.refused(self.org, {PUBLIC, SESSION, MEMBER, STAFF, TEAM, ORGANIZER, STAFF_ACCOUNT}, label='organizer')

    def test_another_team_cannot_read_or_change_a_teams_private_records(self):
        session = self.browser(self.b)
        before = self.stored()
        for route, method, body, access in operations():
            if access not in (TEAM, RECIPIENT) or route == 'api/v1/notifications/':
                continue
            if route == 'api/v1/me/notification-preferences/':  # their own preference
                continue
            with self.subTest(route=route, method=method):
                response = self.send(session, route, method, body)
                self.assertIn(response.status_code, (403, 404), detail(response))
        self.assertEqual(self.stored(), before)
        inbox = self.send(session, 'api/v1/notifications/', 'GET', None).json()
        self.assertNotIn('Private to captain A.', json.dumps(inbox))

    def test_the_intended_role_can_read_each_route(self):
        """The refusals above mean something only if the right account gets through."""
        readers = {PUBLIC: self.a, SESSION: self.a, PARTICIPANT: self.a, MEMBER: self.a, TEAM: self.a,
                   RECIPIENT: self.a,
                   STAFF: self.org, ORGANIZER: self.org, ADMIN: self.admin, TOURNAMENT_ADMIN: self.admin}
        sessions = {}
        for route, method, body, access in operations():
            if method != 'GET':
                continue
            user = readers[access]
            sessions.setdefault(user.pk, self.browser(user))
            with self.subTest(route=route, account=user.username):
                response = self.send(sessions[user.pk], route, method, body)
                # The fixture has no replay or retained log file, and no configured readiness target.
                if route.endswith(('/replay/', '/logs/')):
                    self.assertIn(response.status_code, (200, 404, 503), detail(response))
                else:
                    self.assertEqual(response.status_code, 200, detail(response))
