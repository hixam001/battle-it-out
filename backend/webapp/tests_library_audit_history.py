# SPDX-License-Identifier: AGPL-3.0-only
"""Append-only journals for roster, submission and notification PostgreSQL stores."""
from django.db import DatabaseError, connection
from django.test import TransactionTestCase
from psycopg.conninfo import make_conninfo

from backend.notifications import store as N
from backend.registration import registration as G
from backend.submission_registry import registry as R
from .models import (
    NotificationAuditEvent, NotificationState, RegistrationAuditEvent, RegistrationState,
    SubmissionAuditEvent, SubmissionRegistryState,
)


class LibraryAuditHistory(TransactionTestCase):
    def test_preserves_existing_audit_order_and_rejects_changes(self):
        config = connection.settings_dict
        dsn = make_conninfo(dbname=config['NAME'], user=config['USER'], password=config['PASSWORD'],
                            host=config['HOST'], port=config['PORT'])
        stores = (
            (N.PostgresNotificationStore, N.empty_state(), NotificationState, NotificationAuditEvent, []),
            (G.PostgresRosterStore, G._empty_state(), RegistrationState, RegistrationAuditEvent, None),
            (R.PostgresRegistryStore, R._empty_state(), SubmissionRegistryState, SubmissionAuditEvent, None),
        )
        for factory, initial, state_model, event_model, marker in stores:
            with self.subTest(store=factory.__name__):
                old_event = {'action': 'recorded', 'actor': 'original'}
                if marker is None:
                    # Existing PostgreSQL JSON stores support escaped NULs in legacy metadata.
                    initial['legacy_receipt'] = {'key\x00separator': 'legacy value'}
                    old_event['reason'] = 'legacy\x00value'
                initial['audit'] = [old_event]
                store = factory(dsn)
                self.assertTrue(store.initialize(initial))
                self.assertFalse(store.initialize(initial))
                self.assertEqual(store.snapshot(), initial)
                new_event = {'action': 'appended', 'actor': 'current'}
                with store.transaction() as state:
                    state['audit'].append(new_event)
                self.assertEqual(state_model.objects.get().metadata['audit'], marker)
                self.assertEqual(factory(dsn).snapshot()['audit'], [old_event, new_event])
                self.assertEqual(list(event_model.objects.order_by('sequence').values_list('data', flat=True)),
                                 [old_event, new_event])
                with self.assertRaisesMessage(DatabaseError, 'history is append-only'):
                    event_model.objects.filter(sequence=0).update(data=new_event)
                with self.assertRaisesMessage(DatabaseError, 'history is append-only'):
                    event_model.objects.filter(sequence=0).delete()
