# SPDX-License-Identifier: AGPL-3.0-only
"""Public registration and email verification against real PostgreSQL and the official roster."""
import io
import json
from datetime import UTC, datetime, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.management import CommandError, call_command
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from backend.registration import registration as G
from backend.tournaments import tournaments as T
from . import accounts, attempts, delivery
from . import tests as fixtures
from .models import AccountVerification, AuditEvent, Identity

REGISTER = '/api/v1/auth/register/'
VERIFY = '/api/v1/auth/verify-email/'
RESEND = '/api/v1/auth/verify-email/resend/'
EMAIL = 'new@uni.edu'
PASSWORD = 'chosen-fixture-passphrase'
SENT = []


def record_sender(**message):
    SENT.append(message)


def broken_sender(**message):
    raise OSError('provider down for ' + message['email'])


class RegistrationHelpers(TestCase):
    """A roster with one invited participant and the public account requests."""

    @classmethod
    def setUpTestData(cls):
        fixtures.FeatureAPI.setUpTestData.__func__(cls)

    def setUp(self):
        fixture = fixtures.FeatureAPI()
        fixture.a = self.a
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.rt = fixture.rt
        self.now = fixture.now
        self.make_cup = fixture.make_cup
        SENT.clear()
        self.code = self.invite('open', EMAIL)

    def invite(self, tid, email, team=None):
        self.make_cup(tid, self.now + 2000, self.now + 3000)
        G.import_roster(self.rt.registration, fixtures.ADM, tid, [
            {'email': email, 'team_key': team or tid + '-team', 'team_name': 'Team ' + tid,
             'member_number': 1, 'role': 'captain'}])
        return G.issue_codes(self.rt.registration, fixtures.ADM, tid)['issued'][0]['code']

    def post(self, path, data, *, browser=None, csrf=True, idempotency_key=None):
        browser = browser or Client(enforce_csrf_checks=True)
        token = browser.get('/api/v1/auth/session/').json()['csrf']
        headers = {'HTTP_X_CSRFTOKEN': token} if csrf else {}
        if idempotency_key is not None:
            headers['HTTP_IDEMPOTENCY_KEY'] = idempotency_key
        return browser.post(path, json.dumps(data), content_type='application/json', **headers)

    def register(self, *, tid='open', email=EMAIL, code=None, password=PASSWORD, **options):
        return self.post(REGISTER, {'tournament_id': tid, 'email': email,
                                    'invitation_code': code or self.code, 'password': password}, **options)

    def verify(self, token=None, password=PASSWORD, **options):
        return self.post(VERIFY, {'token': token or SENT[-1]['token'], 'password': password}, **options)

    def login(self, username=EMAIL, password=PASSWORD):
        browser = Client(enforce_csrf_checks=True)
        response = self.post('/api/v1/auth/login/', {'username': username, 'password': password}, browser=browser)
        return browser, response

    def entry(self, tid='open'):
        return G.list_roster(self.rt.registration, fixtures.ADM, tid)[0]

    def users(self):
        return get_user_model().objects.filter(username=EMAIL)


@override_settings(BIO_VERIFICATION_SENDER=__name__ + '.record_sender')
@override_settings(BIO_CODE_PROVES_EMAIL=False)
class RegistrationAPI(RegistrationHelpers):
    def test_resend_recovers_an_expired_link_and_keeps_the_registration_password(self):
        self.assertEqual(self.register().status_code, 201)
        user = self.users().get()
        timestamp = signing.b62_encode(int(datetime.now(UTC).timestamp()) - accounts.TOKEN_MAX_AGE - 60)
        with mock.patch.object(signing.TimestampSigner, 'timestamp', return_value=timestamp):
            expired = accounts.verification_token(user)
        failure = self.verify(expired)
        self.assertEqual((failure.status_code, failure.json()['error']['code']), (410, 'VERIFICATION_EXPIRED'))
        SENT.clear()

        requested = self.post(RESEND, {'email': EMAIL.upper()})
        unrelated = self.post(RESEND, {'email': 'no-claim@uni.edu'})
        self.assertEqual(requested.status_code, 202)
        self.assertEqual(unrelated.status_code, 202)
        self.assertEqual(requested.json(), unrelated.json())
        self.assertEqual(requested.json(), {'status': 'requested', 'delivery': 'queued'})
        message, = SENT
        self.assertEqual((message['email'], message['expires_in']), (EMAIL, accounts.TOKEN_MAX_AGE))
        self.assertEqual(self.verify(message['token'], password='wrong').status_code, 400)
        self.assertFalse(self.users().get().is_active)
        self.assertEqual(self.verify(message['token']).status_code, 200)
        self.assertEqual(self.login()[1].status_code, 200)

        verified = self.post(RESEND, {'email': EMAIL})
        self.assertEqual(verified.json(), requested.json())
        self.assertEqual(len(SENT), 1)

    def test_resend_has_its_own_limits_and_requires_csrf(self):
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.post(RESEND, {'email': EMAIL}, csrf=False).status_code, 403)
        self.assertEqual(self.post(RESEND, {'email': 'invalid'}).status_code, 400)
        SENT.clear()
        for _ in range(attempts.LINK_PER_ADDRESS):
            self.assertEqual(self.post(RESEND, {'email': EMAIL}).status_code, 202)
        self.assertEqual(self.post(RESEND, {'email': EMAIL.upper()}).status_code, 429)
        for index in range(attempts.LINK_PER_SOURCE - attempts.LINK_PER_ADDRESS):
            self.assertEqual(self.post(RESEND, {'email': f'no-claim{index}@uni.edu'}).status_code, 202)
        self.assertEqual(self.post(RESEND, {'email': 'another-source-limit@uni.edu'}).status_code, 429)
        self.assertEqual(len(SENT), attempts.LINK_PER_ADDRESS)
        self.assertEqual(self.post('/api/v1/auth/password-reset/', {'email': EMAIL}).status_code, 202)

    def test_resend_needs_a_pending_roster_link_and_keeps_provider_failures_private(self):
        self.assertEqual(self.register().status_code, 201)
        user = self.users().get()
        identity = Identity.objects.get(user=user)
        with override_settings(BIO_VERIFICATION_SENDER=''):
            for email in (EMAIL, 'no-claim@uni.edu'):
                response = self.post(RESEND, {'email': email})
                self.assertEqual((response.status_code, response.json()),
                                 (202, {'status': 'requested', 'delivery': 'unavailable'}))
        with override_settings(BIO_VERIFICATION_SENDER=__name__ + '.broken_sender'):
            with self.assertLogs(delivery.__name__, level='WARNING') as logged:
                response = self.post(RESEND, {'email': EMAIL})
            self.assertEqual((response.status_code, response.json()),
                             (202, {'status': 'requested', 'delivery': 'queued'}))
            self.assertNotIn(EMAIL, str(logged.output))

        identity.roster_user_id = None
        identity.save(update_fields=['roster_user_id'])
        SENT.clear()
        self.assertEqual(self.post(RESEND, {'email': EMAIL}).status_code, 202)
        self.assertEqual(SENT, [])

    def test_public_registration_across_expiry_extension_and_final_cutoff(self):
        admin = Client(enforce_csrf_checks=True)
        admin.force_login(self.admin)
        root = '/api/v1/tournaments/open/'
        pending_email = 'pending@uni.edu'
        imported = self.post(root + 'roster/import/', {'rows': [{
            'email': pending_email, 'team_key': 'pending', 'team_name': 'Pending',
            'member_number': 1, 'role': 'captain',
        }]}, browser=admin, idempotency_key='deadline-roster')
        self.assertEqual(imported.status_code, 200, imported.content)
        roster = {entry['email']: entry for entry in admin.get(root + 'roster/').json()['items']}
        pending_id = roster[pending_email]['id']
        issued = self.post(root + 'invitation-codes/', {'roster_entry_ids': [pending_id]}, browser=admin)
        self.assertEqual(issued.status_code, 200, issued.content)
        pending_code = issued.json()['issued'][0]['code']

        for refused in (self.register(email='outsider@uni.edu'), self.register(code='AAAAA-AAAAA-AAAAA-AAAAA')):
            self.assertEqual((refused.status_code, refused.json()['error']['code']), (422, 'ROSTER_MISMATCH'))
        original_code = next(row for row in admin.get(root + 'invitation-codes/').json()['items']
                             if row['entry_id'] == roster[EMAIL]['id'])
        self.assertEqual(original_code['status'], 'issued')

        # Move the fixture's stored registration cutoff into the past while uploads stay open.
        with self.rt.tournaments.store.transaction() as state:
            state['tournaments']['open']['deadlines'][T.REGISTRATION] = self.now - 1
        submission_deadline = T.deadline(self.rt.tournaments, 'open', T.SUBMISSION)
        self.assertEqual(self.register().status_code, 410)
        self.assertEqual({row['status'] for row in admin.get(root + 'invitation-codes/').json()['items']}, {'expired'})
        current = admin.get(root).json()
        extended = datetime.fromtimestamp(self.now + 2500, UTC).isoformat()
        csrf = admin.get('/api/v1/auth/session/').json()['csrf']
        late_edit = admin.patch(root, json.dumps({'expected_version': current['version'],
                                                 'registration_deadline': extended}),
                                content_type='application/json', HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(late_edit.status_code, 409, late_edit.content)

        extension = self.post(root + 'extend-deadline/', {
            'deadline_type': T.REGISTRATION, 'new_deadline': extended,
            'reason': 'Extend the registration fixture', 'confirm': True,
        }, browser=admin, idempotency_key='registration-extension')
        self.assertEqual(extension.status_code, 200, extension.content)
        self.assertEqual(T.deadline(self.rt.tournaments, 'open', T.SUBMISSION), submission_deadline)
        self.assertEqual({row['status'] for row in admin.get(root + 'invitation-codes/').json()['items']}, {'issued'})
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.verify().status_code, 200)
        self.assertEqual(self.register(email=pending_email, code=pending_code).status_code, 201)

        with self.rt.tournaments.store.transaction() as state:
            state['tournaments']['open']['deadlines'][T.REGISTRATION] = self.now - 1
        self.assertEqual(self.verify().status_code, 410)
        report = admin.get(root + 'roster/report/').json()
        self.assertTrue(report['closed'])
        self.assertEqual(report['excluded'], [pending_id])
        self.assertEqual(report['counts'], {G.REGISTERED: 1, G.PENDING: 1, G.UNREGISTERED: 0})
        self.assertEqual(self.login()[1].status_code, 200)
        self.assertEqual(self.login(username=pending_email)[1].status_code, 401)

    def test_registration_stays_inactive_until_the_email_and_password_are_proved(self):
        response = self.register(email='  NEW@uni.edu ')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response['Cache-Control'], 'private, no-store')
        body = response.json()
        self.assertEqual(body, {
            'user_id': self.users().get().pk, 'tournament_id': 'open', 'team_id': 'open-team',
            'email_verification_required': True, 'registration_status': 'pending_verification',
            'verification_delivery': 'sent'})
        self.assertFalse(self.users().get().is_active)
        self.assertEqual(self.entry()['status'], G.PENDING)
        self.assertEqual(self.login()[1].status_code, 401)
        self.assertEqual(SENT[-1]['email'], EMAIL)
        self.assertEqual(SENT[-1]['expires_in'], accounts.TOKEN_MAX_AGE)

        verified = self.verify()
        self.assertEqual(verified.status_code, 200, verified.content)
        self.assertEqual(verified.json(), {'status': 'verified', 'registration_status': 'active',
                                           'tournament_ids': ['open']})
        self.assertEqual(self.entry()['status'], G.REGISTERED)
        browser, login = self.login(username='New@Uni.edu')
        self.assertEqual(login.status_code, 200, login.content)
        profile = browser.get('/api/v1/me/').json()
        self.assertEqual(profile['memberships'], [{'tournament_id': 'open', 'team_id': 'open-team'}])
        self.assertEqual(browser.get('/api/v1/notifications/').status_code, 200)
        self.assertEqual(self.verify().status_code, 409)

    def test_wrong_pairs_share_one_answer_and_consume_nothing(self):
        wrong_code = self.register(code='AAAAA-AAAAA-AAAAA-AAAAA')
        unknown = self.register(email='stranger@uni.edu')
        known_account = self.register(email='a@uni.edu', code='AAAAA-AAAAA-AAAAA-AAAAA')
        for response in (wrong_code, unknown, known_account):
            self.assertEqual(response.status_code, 422, response.content)
            self.assertEqual(response.json()['error']['code'], 'ROSTER_MISMATCH')
        self.assertEqual({r.json()['error']['message'] for r in (wrong_code, unknown, known_account)},
                         {'The email and the invitation code do not match the roster.'})
        self.assertFalse(self.users().exists())
        self.assertEqual(self.entry()['status'], G.UNREGISTERED)
        self.assertEqual(self.register().status_code, 201)

    def test_requests_need_csrf_exact_fields_and_a_strong_password(self):
        self.assertEqual(self.register(csrf=False).status_code, 403)
        self.assertEqual(self.verify(token='x', csrf=False).status_code, 403)
        extra = {'tournament_id': 'open', 'email': EMAIL, 'invitation_code': self.code,
                 'password': PASSWORD, 'role': 'admin'}
        self.assertEqual(self.post(REGISTER, extra).status_code, 400)
        self.assertEqual(self.post(REGISTER, {**extra, 'role': 'x', 'email': 5}).status_code, 400)
        self.assertEqual(self.register(email='not-an-address').status_code, 400)
        self.assertEqual(self.register(email='a' * 64 + '@' + 'b' * 60 + '.' + 'c' * 40).status_code, 400)
        self.assertEqual(self.register(tid='../open').status_code, 400)
        weak = self.register(password='12345678')
        self.assertEqual(weak.status_code, 400)
        # The same refusal for a roster email, an unknown one and one with an account.
        self.assertEqual(self.register(email='a@uni.edu', password='12345678').json()['error']['message'],
                         self.register(email='nobody@uni.edu', password='12345678').json()['error']['message'])
        self.assertEqual(self.entry()['status'], G.UNREGISTERED)
        self.assertEqual(Client().get(REGISTER).status_code, 405)

    def test_an_unopened_tournament_and_the_attempt_limit(self):
        self.assertEqual(self.register(tid='missing').status_code, 410)
        for _ in range(G.MAX_FAILS_PER_EMAIL):
            self.assertEqual(self.register(code='AAAAA-AAAAA-AAAAA-AAAAA').status_code, 422)
        limited = self.register()
        self.assertEqual(limited.status_code, 429, limited.content)
        self.assertGreater(int(limited['Retry-After']), 0)
        self.assertEqual(self.entry()['status'], G.UNREGISTERED)

    def test_registration_after_the_deadline_is_refused(self):
        self.make_cup('shut', self.now - 3000, self.now + 3000)
        response = self.register(tid='shut')
        self.assertEqual(response.status_code, 410, response.content)
        self.assertFalse(self.users().exists())

    def test_repeating_registration_sends_a_fresh_link_only_with_the_same_password(self):
        self.assertEqual(self.register().status_code, 201)
        other = self.register(password='another-fixture-passphrase')
        self.assertEqual(other.status_code, 409, other.content)
        self.assertEqual(len(SENT), 1)
        again = self.register()
        self.assertEqual(again.status_code, 201, again.content)
        self.assertEqual(len(SENT), 2)
        self.assertEqual(self.users().count(), 1)
        self.assertEqual(self.verify(password='another-fixture-passphrase').status_code, 400)
        self.assertEqual(self.verify().status_code, 200)

    def test_an_existing_verified_account_joins_a_second_tournament(self):
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.verify().status_code, 200)
        code = self.invite('second', EMAIL)
        SENT.clear()
        response = self.register(tid='second', code=code)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['registration_status'], 'active')
        self.assertFalse(response.json()['email_verification_required'])
        self.assertNotIn('verification_delivery', response.json())
        self.assertEqual(SENT, [])
        self.assertEqual(self.entry('second')['status'], G.REGISTERED)
        self.assertEqual(self.users().count(), 1)

    def test_an_operator_linked_participant_joins_with_the_same_identity(self):
        code = self.invite('second', 'a@uni.edu', team='second-a')
        response = self.register(tid='second', email='a@uni.edu', code=code, password='test-fixture-passphrase')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['user_id'], self.a.pk)
        self.assertEqual(response.json()['registration_status'], 'active')
        self.assertIn('second', G.actor_for(self.rt.registration, 'roster-a').tournament_ids)

    def test_staff_and_suspended_accounts_cannot_be_taken_over(self):
        code = self.invite('second', 'admin@example.org')
        response = self.register(tid='second', email='admin@example.org', code=code,
                                 password='test-fixture-passphrase')
        self.assertEqual(response.status_code, 409, response.content)
        self.assertEqual(self.entry('second')['status'], G.UNREGISTERED)
        get_user_model().objects.filter(pk=self.b.pk).update(is_active=False)
        code = self.invite('third', 'b@uni.edu', team='third-b')
        suspended = self.register(tid='third', email='b@uni.edu', code=code, password='test-fixture-passphrase')
        self.assertEqual(suspended.status_code, 409, suspended.content)
        self.assertEqual(self.entry('third')['status'], G.UNREGISTERED)

    def test_a_right_code_does_not_open_unlimited_password_guesses(self):
        code = self.invite('second', 'a@uni.edu', team='second-a')
        for _ in range(10):
            self.assertEqual(self.register(tid='second', email='a@uni.edu', code=code).status_code, 409)
        self.assertEqual(self.register(tid='second', email='a@uni.edu', code=code,
                                       password='test-fixture-passphrase').status_code, 429)
        self.assertEqual(self.login('captain-a', 'test-fixture-passphrase')[1].status_code, 429)
        self.assertEqual(self.entry('second')['status'], G.UNREGISTERED)

    def test_a_request_stopped_after_the_claim_completes_on_retry(self):
        manager = type(get_user_model().objects)
        with mock.patch.object(manager, 'create_user', side_effect=RuntimeError('fixture stop')):
            with self.assertRaises(RuntimeError):
                self.register()
        self.assertFalse(self.users().exists())
        self.assertEqual(self.entry()['status'], G.PENDING)
        response = self.register()
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(self.verify().status_code, 200)
        self.assertEqual(self.entry()['status'], G.REGISTERED)

    def test_tampered_expired_and_replaced_tokens_are_refused(self):
        self.assertEqual(self.register().status_code, 201)
        token = SENT[-1]['token']
        self.assertEqual(self.verify(token=token + 'x').status_code, 400)
        with mock.patch.object(accounts, 'TOKEN_MAX_AGE', -1):
            self.assertEqual(self.verify(token=token).status_code, 410)
        user = self.users().get()
        user.set_password('replaced-fixture-passphrase')
        user.save()
        self.assertEqual(self.verify(token=token, password='replaced-fixture-passphrase').status_code, 400)
        self.assertFalse(self.users().get().is_active)

    def test_verification_waits_for_an_extension_after_the_deadline(self):
        self.assertEqual(self.register().status_code, 201)
        with self.rt.tournaments.store.transaction() as state:
            state['tournaments']['open']['deadlines'][T.REGISTRATION] = self.now - 1
        late = self.verify()
        self.assertEqual(late.status_code, 410, late.content)
        self.assertFalse(self.users().get().is_active)
        self.assertEqual(self.entry()['status'], G.PENDING)
        T.extend_deadline(self.rt.tournaments, fixtures.ADM, 'open', T.REGISTRATION, self.now + 2500,
                          'fixture', confirm=True)
        self.assertEqual(self.verify().status_code, 200)

    def test_delivery_problems_leave_a_pending_account_for_the_operator(self):
        with override_settings(BIO_VERIFICATION_SENDER=None):
            first = self.register()
        self.assertEqual(first.json()['verification_delivery'], 'unavailable')
        with override_settings(BIO_VERIFICATION_SENDER=__name__ + '.broken_sender'):
            with self.assertLogs(delivery.logger, 'ERROR') as logs:
                second = self.register()
        self.assertEqual(second.status_code, 201, second.content)
        self.assertEqual(second.json()['verification_delivery'], 'failed')
        self.assertNotIn(EMAIL, '\n'.join(logs.output))
        output = io.StringIO()
        call_command('verification_link', EMAIL, reason='Delivered by hand', stdout=output)
        token = output.getvalue().strip().partition('#token=')[2]
        self.assertEqual(self.verify(token=token).status_code, 200)
        self.assertEqual(AuditEvent.objects.filter(action='verification_link_issued').count(), 1)
        self.assertNotIn(token, json.dumps(list(AuditEvent.objects.values('detail'))))
        with self.assertRaises(CommandError):
            call_command('verification_link', EMAIL, reason='Again')

    def test_an_unavailable_roster_store_is_a_redacted_503(self):
        with mock.patch.object(G, 'claim', side_effect=accounts.StoreUnavailable('private path')):
            response = self.register()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private path', response.content.decode())
        self.assertFalse(AccountVerification.objects.exists())
        self.assertFalse(Identity.objects.filter(user__username=EMAIL).exists())


@override_settings(BIO_VERIFICATION_SENDER=__name__ + '.record_sender')
@override_settings(BIO_CODE_PROVES_EMAIL=False)
class AbandonedSignups(RegistrationHelpers):
    """`expire_pending_accounts` removes only sign-ups that nothing can activate any more."""

    def expire(self, *args):
        output = io.StringIO()
        call_command('expire_pending_accounts', *args, stdout=output)
        report = json.loads(output.getvalue())
        return report['expired'], report['kept'], report['failed']

    def age(self, seconds=accounts.TOKEN_MAX_AGE + 60):
        AccountVerification.objects.update(requested_at=timezone.now() - timedelta(seconds=seconds))

    def tournament_status(self, status, tid='open'):
        with self.rt.registration.tournaments.store.transaction() as state:
            state['tournaments'][tid]['status'] = status

    def test_a_signup_in_a_tournament_still_registering_is_kept(self):
        self.assertEqual(self.register().status_code, 201)
        self.age()
        self.assertEqual(self.expire(), (0, 1, 0))
        self.assertEqual(self.verify().status_code, 200)

    def test_a_recent_signup_is_not_looked_at(self):
        self.assertEqual(self.register().status_code, 201)
        self.tournament_status(T.ARCHIVED)
        self.age(seconds=accounts.TOKEN_MAX_AGE - 60)
        self.assertEqual(self.expire(), (0, 0, 0))
        self.assertTrue(self.users().exists())

    def test_a_signup_that_can_no_longer_verify_is_anonymised_once(self):
        self.assertEqual(self.register().status_code, 201)
        user = self.users().get()
        roster = self.entry()
        self.tournament_status(T.RUNNING)
        self.age()

        self.assertEqual(self.expire('--dry-run'), (1, 0, 0))
        self.assertTrue(self.users().exists())
        self.assertEqual(self.expire(), (1, 0, 0))
        self.assertEqual(self.expire(), (0, 0, 0))

        user.refresh_from_db()
        self.assertEqual((user.username, user.email, user.is_active, user.has_usable_password()),
                         (f'deleted-account-{user.pk}', '', False, False))
        self.assertFalse(Identity.objects.filter(user=user).exists())
        self.assertFalse(AccountVerification.objects.filter(user=user).exists())
        self.assertEqual(self.entry(), roster)  # the official roster is the tournament's record
        event = AuditEvent.objects.get(action='pending_account_expired')
        self.assertEqual((event.actor_id_text, event.detail), ('system', {'user_id': str(user.pk)}))
        self.assertEqual(self.verify().status_code, 400)

    def test_one_open_claim_keeps_the_account_and_a_later_signup_starts_again(self):
        self.assertEqual(self.register().status_code, 201)
        second = self.invite('later', EMAIL)
        self.assertEqual(self.register(tid='later', code=second).status_code, 201)
        self.tournament_status(T.COMPLETED)
        self.age()
        self.assertEqual(self.expire(), (0, 1, 0))
        self.tournament_status(T.ARCHIVED, 'later')
        self.assertEqual(self.expire(), (1, 0, 0))

        third = self.invite('next', EMAIL)
        self.assertEqual(self.register(tid='next', code=third, password='another-fixture-passphrase').status_code, 201)
        self.assertEqual(self.verify(password='another-fixture-passphrase').status_code, 200)

    def test_verified_and_operator_accounts_are_never_expired(self):
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.verify().status_code, 200)
        self.tournament_status(T.ARCHIVED)
        self.age()
        self.assertEqual(self.expire(), (0, 0, 0))
        self.assertEqual(self.login()[1].status_code, 200)

