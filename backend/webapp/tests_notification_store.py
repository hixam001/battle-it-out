# SPDX-License-Identifier: AGPL-3.0-only
"""PostgreSQL notification and outbox persistence against a real database."""
import io
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import Client, TransactionTestCase
from psycopg.conninfo import make_conninfo

from backend.match_orchestrator.store import StoreError, StoreUnavailable
from backend.notifications import notifications as N
from backend.notifications.store import NOTIFICATION_DATABASE, NotificationStore, PostgresNotificationStore
from backend.services.email_alert_receipts import POSTGRES_ENV
from backend.services.runner import Config, Runtime
from backend.submission_registry.registry import Actor
from .models import EmailAlertReceipt, Identity


class PostgreSQLNotificationStore(TransactionTestCase):
    def setUp(self):
        settings = connection.settings_dict
        self.dsn = make_conninfo(
            dbname=settings['NAME'], user=settings['USER'], password=settings['PASSWORD'],
            host=settings['HOST'], port=settings['PORT'],
        )
        self.environment = mock.patch.dict(os.environ, {NOTIFICATION_DATABASE: self.dsn})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.file = Path(temporary.name) / 'notifications.json'
        self.enterContext(self.settings(BIO_DATA_DIR=self.file.parent))
        self.alice = Actor('alice', 'participant')
        self.bob = Actor('bob', 'participant')
        self.admin = Actor('staff', 'admin')

    def notify(self, center, key, users=('alice',)):
        return N.notify(center, 'team_excluded', 'cup', users, {'team': 'ta'}, event_key=key)

    def sign_in_alice(self):
        account = get_user_model().objects.create_user('alice')
        Identity.objects.create(user=account, role='participant', roster_user_id=self.alice.user_id)
        self.client.force_login(account)

    def test_provider_outage_keeps_dashboard_notices_and_retries_after_restart(self):
        call_command('import_notifications', '--empty', stdout=io.StringIO())
        self.sign_in_alice()
        bob_user = get_user_model().objects.create_user('bob')
        Identity.objects.create(user=bob_user, role='participant', roster_user_id=self.bob.user_id)
        bob_client = Client()
        bob_client.force_login(bob_user)
        disabled = bob_client.patch('/api/v1/me/notification-preferences/',
                                    {'email_enabled': False}, content_type='application/json')
        self.assertEqual(disabled.status_code, 200, disabled.content)

        receiver = {'alice': 'alice@example.org', 'bob': 'bob@example.org'}
        provider = mock.Mock(side_effect=[TimeoutError('Private provider address'), 'fixture-receipt'])
        config = Config(self.file.parent, self.file.parent / 'unused.jar', '3.15')
        adapters = {'send': provider, 'address_of': receiver.get}
        runtime = Runtime(config, adapters)
        self.assertEqual(self.notify(runtime.notifications, 'outage', ('alice', 'bob')), {
            'created': 2, 'existing': 0, 'email_queued': 1,
        })
        delivery_id = N.notification_id('outage', 'alice')
        state = runtime.notifications.store.snapshot()
        self.assertEqual(set(state['deliveries']), {delivery_id})
        due = state['deliveries'][delivery_id]['next_at']

        def notice(client):
            response = client.get('/api/v1/notifications/')
            self.assertEqual(response.status_code, 200, response.content)
            item, = response.json()['items']
            return item

        alice_notice, bob_notice = notice(self.client), notice(bob_client)
        self.assertEqual((alice_notice['email_status'], bob_notice['email_status']), ('pending', 'disabled'))
        first = runtime.emails(now=lambda: due)
        self.assertEqual((first['retry'], first['sent']), (1, 0))
        self.assertEqual((notice(self.client), notice(bob_client)), (alice_notice, bob_notice))

        restarted = Runtime(config, adapters)
        delivery = restarted.notifications.store.snapshot()['deliveries'][delivery_id]
        retry_at = delivery['next_at']
        self.assertEqual((delivery['attempts'], delivery['last_error']), (1, 'TimeoutError'))
        self.assertEqual(retry_at, due + N.default_backoff(1))
        self.assertEqual(restarted.emails(now=lambda: retry_at - 1)['sent'], 0)
        self.assertEqual(provider.call_count, 1)
        self.assertEqual(restarted.emails(now=lambda: retry_at)['sent'], 1)
        self.assertEqual(provider.call_count, 2)
        self.assertEqual(provider.call_args_list[0], provider.call_args_list[1])
        self.assertEqual(provider.call_args.args[0]['idempotency_key'], delivery_id)
        self.assertEqual(notice(self.client), {**alice_notice, 'email_status': 'sent'})
        self.assertEqual(notice(bob_client), bob_notice)

        finished = Runtime(config, adapters)
        self.assertEqual(finished.emails(now=lambda: retry_at + 1)['sent'], 0)
        self.assertEqual(provider.call_count, 2)
        receipt = N.delivery_status(finished.notifications, self.admin, delivery_id)
        self.assertEqual((receipt['provider_message_id'], receipt['attempts']), ('fixture-receipt', 2))

    def test_failed_email_alert_retries_and_is_recorded_once(self):
        call_command('import_notifications', '--empty', stdout=io.StringIO())
        self.sign_in_alice()
        self.enterContext(mock.patch.dict(os.environ, {POSTGRES_ENV: self.dsn}))
        config = Config(self.file.parent, self.file.parent / 'unused.jar', '3.15')
        sender = mock.Mock(side_effect=N.Permanent('Private provider rejection'))
        alert = mock.Mock(side_effect=[OSError('Private alert failure'), None])
        adapters = {'send': sender, 'address_of': lambda _: 'alice@example.org', 'alert': alert}
        runtime = Runtime(config, adapters)
        self.notify(runtime.notifications, 'permanent-outage')
        delivery_id = N.notification_id('permanent-outage', 'alice')
        self.assertEqual(runtime.emails()['failed'], 1)
        response = self.client.get('/api/v1/notifications/')
        self.assertEqual(response.status_code, 200, response.content)
        notice, = response.json()['items']
        self.assertEqual((notice['id'], notice['email_status']), (delivery_id, 'failed'))
        self.assertNotIn('Private provider rejection', response.content.decode())

        self.assertEqual(runtime.alerts()['email_alert_failures'], 1)
        self.assertFalse(EmailAlertReceipt.objects.filter(pk=delivery_id).exists())
        self.assertEqual(Runtime(config, adapters).alerts()['delivered'], 1)
        self.assertTrue(EmailAlertReceipt.objects.filter(pk=delivery_id).exists())
        self.assertEqual(Runtime(config, adapters).alerts()['delivered'], 0)
        self.assertEqual(alert.call_args_list, [mock.call({
            'id': delivery_id, 'incident_type': 'email_delivery_failed', 'attempt_count': 1,
        })] * 2)

    def test_import_preserves_inbox_preferences_and_pending_deliveries(self):
        file = N.Notifications(NotificationStore(self.file))
        N.update_preferences(file, self.bob, {'email_enabled': False})
        self.notify(file, 'first', ('alice', 'bob'))
        notification = N.notification_id('first', 'alice')
        N.mark_read(file, self.alice, notification)
        snapshot = file.store.snapshot()
        original = self.file.read_bytes()
        center = N.Notifications.at(self.file)
        with self.assertRaises(StoreError):
            center.store.snapshot()
        for expected in ('Initialized PostgreSQL notification storage.', 'The snapshot is already imported.'):
            output = io.StringIO()
            call_command('import_notifications', self.file, stdout=output)
            self.assertIn(expected, output.getvalue())
        self.assertEqual(center.store.snapshot(), snapshot)
        self.assertFalse(N.get_preferences(center, self.bob)['email_enabled'])
        self.assertTrue(N.list_notifications(center, self.alice)['items'][0]['read'])
        self.assertFalse(N.list_notifications(center, self.bob)['items'][0]['read'])
        self.sign_in_alice()
        response = self.client.get('/api/v1/notifications/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.json()['items']], [notification])

        sent = []
        N.deliver_emails(center, lambda message: sent.append(message['idempotency_key']) or 'receipt',
                         lambda _user: 'local@example.org')
        restart = N.Notifications.at(self.file)
        self.assertEqual(N.delivery_status(restart, self.admin, notification)['provider_message_id'], 'receipt')
        self.assertEqual(sent, [notification])
        with self.assertRaises(CommandError):
            call_command('import_notifications', self.file)
        self.assertEqual(self.file.read_bytes(), original)

    def test_unavailable_postgres_store_returns_redacted_503_and_recovers(self):
        call_command('import_notifications', '--empty', stdout=io.StringIO())
        self.sign_in_alice()
        url = '/api/v1/me/notification-preferences/'
        unavailable = make_conninfo(self.dsn, host=str(self.file.parent / 'unavailable'))
        with mock.patch.dict(os.environ, {NOTIFICATION_DATABASE: unavailable}):
            with self.assertRaisesRegex(StoreUnavailable, '^The PostgreSQL store is unavailable$'):
                N.Notifications.at(self.file).store.snapshot()
            for response in (
                self.client.get(url),
                self.client.patch(url, {'email_enabled': False}, content_type='application/json'),
            ):
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response['Cache-Control'], 'private, no-store')
                self.assertEqual(response.json(), {'error': {
                    'code': 'SERVICE_UNAVAILABLE',
                    'message': 'The service is temporarily unavailable. Try again later.',
                    'details': {},
                    'request_id': response['X-Request-ID'],
                }})
        self.assertTrue(self.client.get(url).json()['email_enabled'])
        response = self.client.patch(url, {'email_enabled': False}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.client.get(url).json()['email_enabled'])

    def test_concurrent_publication_deduplicates_and_preserves_both_events(self):
        call_command('import_notifications', '--empty', stdout=io.StringIO())
        center = N.Notifications.at(self.file)
        with ThreadPoolExecutor(max_workers=3) as threads:
            submissions = [threads.submit(self.notify, center, key) for key in ('shared', 'shared', 'another')]
            self.assertCountEqual([future.result(timeout=10)['created'] for future in submissions], [0, 1, 1])
        state = center.store.snapshot()
        ids = {N.notification_id(key, 'alice') for key in ('shared', 'another')}
        self.assertEqual(set(state['inbox']['alice']), ids)
        self.assertEqual(set(state['deliveries']), ids)

    def test_exiting_before_commit_leaves_the_complete_notice_retryable(self):
        call_command('import_notifications', '--empty', stdout=io.StringIO())
        child = '''
import os
import sys
from contextlib import contextmanager

import psycopg
from backend.notifications import notifications as N

connect = psycopg.connect

@contextmanager
def exit_before_commit(*args, **kwargs):
    with connect(*args, **kwargs) as connection:
        yield connection
        os._exit(73)

psycopg.connect = exit_before_commit
N.notify(N.Notifications.at(sys.argv[1]), 'team_excluded', 'cup', ['alice'], {'team': 'ta'}, event_key='retry')
'''
        result = subprocess.run(
            [sys.executable, '-c', child, str(self.file)], cwd=Path(__file__).resolve().parents[2],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 73, result.stderr)
        store = PostgresNotificationStore(self.dsn)
        self.assertEqual(store.snapshot()['notifications'], {})
        self.assertEqual(store.snapshot()['deliveries'], {})
        self.assertEqual(self.notify(N.Notifications(store), 'retry')['created'], 1)
        self.assertEqual(self.notify(N.Notifications(store), 'retry')['created'], 0)
