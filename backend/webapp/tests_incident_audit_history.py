# SPDX-License-Identifier: AGPL-3.0-only
"""PostgreSQL worker incident actions survive operational changes and purge."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import DatabaseError, connection
from django.test import TransactionTestCase, override_settings
from psycopg.conninfo import make_conninfo

from backend.match_orchestrator import match_store as M, replays as P
from backend.match_orchestrator.store import StoreError, empty_state
from backend.work_queue import jobs as J
from .models import IncidentAuditEvent


class IncidentAuditHistory(TransactionTestCase):
    def setUp(self):
        config = connection.settings_dict
        dsn = make_conninfo(dbname=config['NAME'], user=config['USER'], password=config['PASSWORD'],
                            host=config['HOST'], port=config['PORT'])
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(override_settings(BIO_DATA_DIR=root))
        self.enterContext(patch.dict(os.environ, dict.fromkeys(
            (M.MATCH_DATABASE, J.QUEUE_DATABASE, P.REPLAY_INDEX_DATABASE), dsn,
        )))
        self.stores = (
            ('match', M.PostgresMatchStore(dsn), empty_state()),
            ('queue', J.PostgresQueueStore(dsn), J._empty()),
            ('replay', P.PostgresReplayIndex(dsn, root / 'replays.json'), P._empty_index()),
        )

    @staticmethod
    def opened(source):
        return {
            'id': f'{source}-incident', 'created_at': '2026-12-06T00:00:00Z',
            'incident_type': 'worker_failure', 'tournament_id': 'cup', 'attempt_count': 2,
            'status': 'open', 'details_redacted': 'private worker detail',
            'alert_error': 'private delivery detail', 'resolved_at': None, 'resolved_by': None,
        }

    def test_opening_and_resolution_are_immutable_and_never_copy_worker_details(self):
        for source, store, state in self.stores:
            with self.subTest(source=source):
                original = self.opened(source)
                state['incidents'].append(original)
                self.assertTrue(store.initialize(state))
                self.assertFalse(store.initialize(state))
                query = IncidentAuditEvent.objects.filter(source=source).order_by('id')
                self.assertEqual(list(query.values_list('action', flat=True)), ['opened'])
                with store.transaction() as current:
                    incident = current['incidents'][0]
                    incident.update(alert_error=None, alerted_admin_at='2026-12-06T00:01:00Z')
                self.assertEqual(query.count(), 1)
                with store.transaction() as current:
                    current['incidents'][0].update(
                        status='resolved', resolved_at='2026-12-06T00:02:00Z', resolved_by='operator',
                        resolution_reason='Rehearsed worker recovery.'
                    )
                self.assertEqual(list(query.values_list('action', flat=True)), ['opened', 'resolved'])
                opening, resolution = query.values_list('data', flat=True)
                self.assertEqual(opening, {key: original[key] for key in
                                           ('id', 'created_at', 'incident_type', 'tournament_id', 'attempt_count')})
                self.assertEqual(resolution['resolution_reason'], 'Rehearsed worker recovery.')
                with self.assertRaisesMessage(DatabaseError, 'history is append-only'):
                    query.filter(action='opened').update(data={'id': 'changed'})
                with self.assertRaisesMessage(DatabaseError, 'history is append-only'):
                    query.filter(action='resolved').delete()
                with self.assertRaisesMessage(StoreError, 'incident resolutions are append-only'):
                    with store.transaction() as current:
                        current['incidents'][0]['resolution_reason'] = 'Changed'
                with store.transaction() as current:
                    current['incidents'].clear()
                self.assertEqual(store.audit_incidents(), [{**opening, **resolution}])

    def test_admin_audit_reads_retained_replay_history_with_current_role_scope(self):
        for source, store, state in self.stores:
            store.initialize(state)
            if source != 'replay':
                continue
            with store.transaction() as current:
                current['incidents'].append(self.opened(source))
            with store.transaction() as current:
                current['incidents'].clear()
        user_model = get_user_model()
        admin = user_model.objects.create_superuser('incident-admin')
        participant = user_model.objects.create_user('incident-participant')
        route = '/api/v1/admin/audit-logs/'
        self.client.force_login(participant)
        self.assertEqual(self.client.get(route).status_code, 403)
        self.client.force_login(admin)
        visible = self.client.get(route, {'tournament_id': 'cup'})
        self.assertEqual(visible.status_code, 200, visible.content)
        entry, = visible.json()['items']
        self.assertEqual((entry['id'], entry['action']), ('incident-replay-incident-0', 'incident_opened'))
        self.assertEqual(entry['detail']['incident_source'], 'replay')
        self.assertNotIn('private worker detail', visible.content.decode())
        self.assertEqual(self.client.get(route, {'tournament_id': 'other'}).json()['items'], [])
