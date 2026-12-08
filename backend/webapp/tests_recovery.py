# SPDX-License-Identifier: AGPL-3.0-only
"""Password reset against real PostgreSQL and the official roster (BIO-508, CN-172)."""
import io
import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.management import CommandError, call_command
from django.test import override_settings

from backend.registration import registration as G
from . import accounts, attempts, recovery
from . import tests_accounts as base
from .models import AccountVerification, AuditEvent, Identity, LoginAttempt

REQUEST = '/api/v1/auth/password-reset/'
CONFIRM = '/api/v1/auth/password-reset/confirm/'
CHANGE = '/api/v1/me/password/'
NEW = 'replacement-fixture-passphrase'
RESETS = []


def reset_sender(**message):
    RESETS.append(message)


def broken_reset_sender(**message):
    raise OSError('provider down for ' + message['email'])


@override_settings(BIO_VERIFICATION_SENDER=base.__name__ + '.record_sender',
                   BIO_PASSWORD_RESET_SENDER=__name__ + '.reset_sender')
@override_settings(BIO_CODE_PROVES_EMAIL=False)
class PasswordReset(base.RegistrationHelpers):
    def setUp(self):
        super().setUp()
        RESETS.clear()

    def active(self):
        self.register()
        self.verify()
        return self.users().get()

    def ask(self, email=base.EMAIL, **options):
        return self.post(REQUEST, {'email': email}, **options)

    def confirm(self, token=None, password=NEW, **options):
        return self.post(CONFIRM, {'token': token or RESETS[-1]['token'], 'password': password}, **options)

    def test_a_link_changes_the_password_once_and_ends_other_sessions(self):
        user = self.active()
        browser, login = self.login()
        self.assertEqual(login.status_code, 200)
        asked = self.ask(email='  New@Uni.edu ')
        self.assertEqual((asked.status_code, asked.json()), (202, {'status': 'requested', 'delivery': 'queued'}))
        self.assertEqual((RESETS[-1]['email'], RESETS[-1]['expires_in']), (base.EMAIL, 3600))
        changed = self.confirm()
        self.assertEqual((changed.status_code, changed.json()),
                         (200, {'status': 'reset', 'verified_email': False}), changed.content)
        self.assertEqual(browser.get('/api/v1/me/').status_code, 401)
        self.assertEqual(self.login()[1].status_code, 401)
        self.assertEqual(self.login(password=NEW)[1].status_code, 200)
        again = self.confirm(password=NEW + '-again')
        self.assertEqual((again.status_code, again.json()['error']['message']), (400, recovery.INVALID))
        event = AuditEvent.objects.get(action='password_reset')
        self.assertEqual(event.detail, {'user_id': str(user.pk), 'verified_email': False})
        self.assertNotIn(RESETS[-1]['token'], json.dumps(list(AuditEvent.objects.values_list('detail', flat=True))))

    def test_every_address_is_answered_alike_and_only_participants_get_a_link(self):
        self.active()
        User = get_user_model()
        User.objects.filter(pk=self.admin.pk).update(email='admin@uni.edu')
        User.objects.filter(pk=self.org.pk).update(email='organizer@uni.edu')
        User.objects.filter(pk=self.outsider.pk).update(email='unlinked@uni.edu')
        RESETS.clear()
        answers = []
        for number, email in enumerate(('nobody@uni.edu', 'admin@uni.edu', 'organizer@uni.edu', 'unlinked@uni.edu')):
            response = self.post(REQUEST, {'email': email})
            answers.append((response.status_code, response.json()))
        self.assertEqual(set(map(json.dumps, answers)),
                         {json.dumps((202, {'status': 'requested', 'delivery': 'queued'}))})
        self.assertEqual(RESETS, [])
        User.objects.filter(pk=self.users().get().pk).update(is_active=False)   # suspended, not pending
        self.assertEqual(self.ask().status_code, 202)
        self.assertEqual(RESETS, [])

    def test_a_link_stops_working_when_the_account_may_no_longer_recover(self):
        user = self.active()
        self.ask()
        token = RESETS[-1]['token']
        Identity.objects.filter(user=user).update(role='organizer')
        self.assertEqual(self.confirm(token).status_code, 400)
        Identity.objects.filter(user=user).update(role='participant')
        get_user_model().objects.filter(pk=user.pk).update(is_active=False)
        self.assertEqual(self.confirm(token).status_code, 400)
        self.assertTrue(get_user_model().objects.get(pk=user.pk).check_password(base.PASSWORD))

    def test_expired_forged_and_foreign_tokens_and_weak_passwords_change_nothing(self):
        user = self.active()
        self.ask()
        token = RESETS[-1]['token']
        with mock.patch.object(recovery, 'TOKEN_MAX_AGE', -1):
            self.assertEqual(self.confirm(token).status_code, 410)
        for bad in (token[:-2] + 'xx', 'x', signing.dumps({'u': user.pk, 'p': 'x'}, salt=recovery.TOKEN_SALT),
                    accounts.verification_token(user),
                    signing.dumps({'u': 999999, 'p': 'x'}, salt=recovery.TOKEN_SALT)):
            with self.subTest(bad=bad[:20]):
                self.assertEqual(self.confirm(bad).status_code, 400)
        self.assertEqual(self.confirm(token, password='12345678').status_code, 400)
        self.assertEqual(self.confirm(token, csrf=False).status_code, 403)
        self.assertEqual(self.ask(csrf=False).status_code, 403)
        self.assertEqual(self.ask(email='not-an-address').status_code, 400)
        self.assertTrue(get_user_model().objects.get(pk=user.pk).check_password(base.PASSWORD))
        self.assertEqual(self.confirm(token).status_code, 200)

    def test_a_link_verifies_a_waiting_claim_and_discards_its_unproved_password(self):
        self.register()
        verification_token = base.SENT[-1]['token']
        self.assertEqual(self.entry()['status'], G.PENDING)
        self.ask()
        changed = self.confirm()
        self.assertEqual(changed.json(), {'status': 'reset', 'verified_email': True}, changed.content)
        self.assertEqual(self.entry()['status'], G.REGISTERED)
        self.assertIsNotNone(AccountVerification.objects.get(user=self.users().get()).verified_at)
        self.assertEqual(self.login(password=NEW)[1].status_code, 200)
        self.assertEqual(self.login()[1].status_code, 401)
        self.assertEqual(self.verify(verification_token).status_code, 400)

    def test_a_waiting_claim_cannot_be_verified_after_registration_closed(self):
        self.register()
        self.ask()
        with mock.patch.object(G, 'confirm_email', side_effect=G.Closed('closed')):
            self.assertEqual(self.confirm().status_code, 410)
        self.assertFalse(self.users().get().is_active)
        self.assertTrue(self.users().get().check_password(base.PASSWORD))

    def test_requests_are_limited_per_address_and_source_without_touching_sign_in(self):
        self.active()
        for _ in range(attempts.LINK_PER_ADDRESS):
            self.assertEqual(self.ask().status_code, 202)
        self.assertEqual(self.ask().status_code, 429)
        for number in range(attempts.LINK_PER_SOURCE - attempts.LINK_PER_ADDRESS):
            self.assertEqual(self.ask(email=f'other{number}@uni.edu').status_code, 202)
        self.assertEqual(self.ask(email='last@uni.edu').status_code, 429)
        self.assertEqual(len(RESETS), attempts.LINK_PER_ADDRESS)
        self.assertEqual(self.login()[1].status_code, 200)

    def test_a_reset_lifts_the_sign_in_lock_of_that_account(self):
        self.active()
        LoginAttempt.objects.all().delete()
        for _ in range(10):
            self.assertEqual(self.login(password='wrong-fixture-passphrase')[1].status_code, 401)
        LoginAttempt.objects.filter(key=attempts.digest('source\0' + '127.0.0.1')).delete()
        self.assertEqual(self.login()[1].status_code, 429)
        self.ask()
        self.confirm()
        self.assertEqual(self.login(password=NEW)[1].status_code, 200)

    def test_delivery_trouble_is_not_visible_in_the_answer(self):
        self.active()
        with override_settings(BIO_PASSWORD_RESET_SENDER=__name__ + '.broken_reset_sender'), \
                self.assertLogs('backend.webapp.delivery', 'ERROR') as logs:
            self.assertEqual(self.ask().json(), {'status': 'requested', 'delivery': 'queued'})
        self.assertNotIn(base.EMAIL, ''.join(logs.output))
        with override_settings(BIO_PASSWORD_RESET_SENDER=None):
            self.assertEqual(self.ask().json(), {'status': 'requested', 'delivery': 'unavailable'})
        self.assertEqual(RESETS, [])

    def test_an_operator_can_issue_a_link_for_a_participant_only(self):
        user = self.active()
        out = io.StringIO()
        call_command('password_reset_link', 'NEW@uni.edu', reason='No sender', stdout=out)
        token = out.getvalue().strip().removeprefix('/reset-password#token=')
        self.assertEqual(self.confirm(token).status_code, 200)
        self.assertEqual(AuditEvent.objects.get(action='password_reset_link_issued').detail,
                         {'user_id': str(user.pk), 'reason': 'No sender'})
        for email, reason in (('nobody@uni.edu', 'x'), (base.EMAIL, ' ')):
            with self.assertRaises(CommandError):
                call_command('password_reset_link', email, reason=reason)


class PasswordChange(base.RegistrationHelpers):
    """A signed-in account replaces its own password (CN-219)."""
    OLD = 'test-fixture-passphrase'

    def change(self, browser, current=OLD, new=NEW, **options):
        return self.post(CHANGE, {'current_password': current, 'new_password': new}, browser=browser, **options)

    def signed_in(self, username, password=OLD):
        browser, response = self.login(username, password)
        self.assertEqual(response.status_code, 200, response.content)
        return browser

    def me(self, browser):
        return browser.get('/api/v1/me/').status_code

    def test_every_kind_of_account_changes_its_own_password_and_only_that_browser_stays(self):
        for username in ('captain-a', 'organizer', 'admin'):
            with self.subTest(account=username):
                here, elsewhere = self.signed_in(username), self.signed_in(username)
                response = self.change(here)
                self.assertEqual((response.status_code, response.json()['status']), (200, 'changed'))
                self.assertEqual(response['Cache-Control'], 'private, no-store')
                self.assertEqual((self.me(here), self.me(elsewhere)), (200, 401))
                self.assertEqual(self.login(username, self.OLD)[1].status_code, 401)
                self.assertEqual(self.login(username, NEW)[1].status_code, 200)
                user = get_user_model().objects.get(username=username)
                event = AuditEvent.objects.get(action='password_changed', actor_id_text=str(user.pk))
                self.assertEqual(event.detail, {'user_id': str(user.pk)})

    def test_the_returned_token_serves_the_next_request_of_the_same_browser(self):
        browser = self.signed_in('organizer')
        token = self.change(browser).json()['csrf']
        response = browser.post(CHANGE, json.dumps({'current_password': NEW, 'new_password': self.OLD}),
                                content_type='application/json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200, response.content)

    def test_refused_requests_change_nothing(self):
        browser = self.signed_in('captain-a')
        before = get_user_model().objects.get(username='captain-a').password
        for current, new in (('not-the-password', NEW), (self.OLD, self.OLD), (self.OLD, 'short'),
                             (self.OLD, 'password123'), (self.OLD, 'x' * 257), ('', NEW)):
            with self.subTest(current=current[:20], new=new[:20]):
                self.assertEqual(self.change(browser, current, new).status_code, 400)
        self.assertEqual(self.post(CHANGE, {'new_password': NEW}, browser=browser).status_code, 400)
        self.assertEqual(self.change(browser, csrf=False).status_code, 403)
        self.assertEqual(self.change(None).status_code, 401)
        self.assertEqual(get_user_model().objects.get(username='captain-a').password, before)
        self.assertFalse(AuditEvent.objects.filter(action='password_changed').exists())

    def test_guessing_the_current_password_is_limited(self):
        browser = self.signed_in('captain-a')
        statuses = [self.change(browser, 'wrong-guess').status_code for _ in range(attempts.LIMIT + 1)]
        self.assertEqual(statuses, [400] * attempts.LIMIT + [429])
        self.assertEqual(self.change(browser).status_code, 429)

    def test_a_change_ends_an_unused_reset_link(self):
        user = get_user_model().objects.get(username='captain-a')
        token = recovery.reset_token(user)
        self.assertEqual(self.change(self.signed_in('captain-a')).status_code, 200)
        response = self.post(CONFIRM, {'token': token, 'password': 'another-fixture-passphrase'})
        self.assertEqual(response.status_code, 400)
