# SPDX-License-Identifier: AGPL-3.0-only
"""Permanent tournament deletion over HTTP with retained audit (BIO-609, SRD-069, CN-150/154)."""
import io
import json
import time
from unittest import mock

from django.core.management import call_command
from django.db import DatabaseError, transaction
from django.test import Client, TestCase

from backend.notifications import notifications as N, sources as NS
from backend.submission_registry import registry as R
from backend.tournaments import tournaments as T
from backend.work_queue import jobs as J
from . import tests as fixtures
from . import tournament_deletion as X
from .models import AuditEvent, Dispute, DisputeEvent, OrganizerAssignment

CUP = '/api/v1/tournaments/cup/'
BODY = {'confirm': True, 'reason': 'Removed at the organisers\' request.'}


class PermanentDeletion(TestCase):
    @classmethod
    def setUpTestData(cls):
        fixtures.FeatureAPI.setUpTestData.__func__(cls)

    def setUp(self):
        fixture = fixtures.FeatureAPI()
        fixture.a = self.a
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture, self.rt = fixture, fixture.rt
        fixture.client.force_authenticate(self.a)
        self.dispute = fixture.open()
        fixture.make_cup('other', fixture.now + 3000, fixture.now + 5000)
        N.notify(self.rt.notifications, 'announcement', 'cup', ['roster-a'],
                 {'headline': 'Fixture', 'message': 'Cup notice.'}, event_key='cup-notice')
        N.notify(self.rt.notifications, 'announcement', 'other', ['roster-a'],
                 {'headline': 'Fixture', 'message': 'Other notice.'}, event_key='other-notice')
        found = X.inventory(self.rt, 'cup')
        self.found = found
        self.data = self.rt.config.data_dir
        for match_id in found['matches']:
            for path in (self.data / 'live' / f'{match_id}.json',
                         self.data / 'out' / 'matches' / match_id / 'attempt-1' / 'server.log'):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('fixture')
        for submission_id in found['submissions']:
            path = self.data / 'out' / 'checks' / submission_id / 'run' / 'server.log'
            path.parent.mkdir(parents=True)
            path.write_text('fixture')
        with self.rt.tournaments.store.transaction() as state:
            state['tournaments']['cup']['status'] = T.ARCHIVED
        self.admin_session = self.browser(self.admin)

    def browser(self, user):
        client = Client(enforce_csrf_checks=True)
        client.force_login(user)
        client.csrf = client.get('/api/v1/auth/session/').json()['csrf']
        return client

    def delete(self, client=None, body=BODY, path=CUP):
        client = client or self.admin_session
        return client.generic('DELETE', path, json.dumps(body), content_type='application/json',
                              headers={'X-CSRFToken': client.csrf})

    def feed(self, query='?tournament_id=cup&limit=200'):
        response = self.admin_session.get('/api/v1/admin/audit-logs/' + query)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()['items']

    @staticmethod
    def comparable(items):
        return {item['id']: (item['source'], item['action'], item['created_at'], item['tournament_id'],
                             json.dumps(item['detail'], sort_keys=True)) for item in items}

    def source_files(self):
        return [self.rt.flow.registry.root / sid for sid in self.found['submissions']]

    def test_preview_counts_what_will_go_before_anything_changes(self):
        response = self.admin_session.get(CUP + 'deletion-preview/')
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual((body['deletable'], body['blocked_reason'], body['operational_data']), (True, None, 'present'))
        counts = body['counts']
        self.assertEqual((counts['roster_entries'], counts['submissions'], counts['notifications'],
                          counts['organizer_assignments'], counts['disputes_kept']), (2, 2, 1, 1, 1))
        self.assertGreaterEqual(counts['matches'], 1)
        self.assertTrue(all(path.is_dir() for path in self.source_files()))

    def test_deletion_removes_operational_data_and_keeps_every_audit_entry(self):
        before = self.comparable(self.feed())
        self.assertLessEqual({'submissions', 'series', 'tournament', 'registration', 'web'},
                             {item[0] for item in before.values()})
        other = self.rt.notifications.store.snapshot()
        response = self.delete()
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual((body['status'], body['operational_data']), ('deleted', 'removed'))
        self.assertTrue(body['audit_event_id'].startswith('tournament-'))

        after = self.comparable(self.feed())
        self.assertEqual({key: value for key, value in after.items() if key in before}, before)
        self.assertEqual(len(self.feed()), len(after))
        added = {value[1] for key, value in after.items() if key not in before}
        self.assertLessEqual({'delete', 'purge', 'organizer_revoked', 'tournament_data_removed'}, added)
        everything = self.feed('?limit=200')
        self.assertEqual(len({item['id'] for item in everything}), len(everything))
        self.assertTrue(all(item['tournament_id'] == 'cup' for item in everything if item['id'] in before))

        rt = self.rt
        self.assertEqual(X.inventory(rt, 'cup'), {'submissions': set(), 'brackets': set(), 'series': set(),
                                                  'matches': set(), 'jobs': set(), 'running_jobs': 0})
        self.assertNotIn('cup', rt.registration.store.snapshot()['tournaments'])
        self.assertNotIn('a@uni.edu', json.dumps(rt.registration.store.snapshot()['tournaments']))
        notices = rt.notifications.store.snapshot()['notifications'].values()
        self.assertEqual([n['tournament_id'] for n in notices], ['other'])
        self.assertTrue(all(not path.exists() for path in self.source_files()))
        for match_id in self.found['matches']:
            self.assertFalse((self.data / 'live' / f'{match_id}.json').exists())
            self.assertFalse((self.data / 'out' / 'matches' / match_id).exists())
        for submission_id in self.found['submissions']:
            self.assertFalse((self.data / 'out' / 'checks' / submission_id).exists())
        self.assertFalse(OrganizerAssignment.objects.filter(tournament_id='cup', active=True).exists())
        self.assertEqual((Dispute.objects.count(), DisputeEvent.objects.count() >= 1), (1, True))
        self.assertIn('other', rt.tournaments.store.snapshot()['tournaments'])
        self.assertEqual(self.browser(self.a).get(CUP + 'bracket/').status_code, 404)
        self.assertEqual(self.admin_session.get(CUP).status_code, 404)
        operations = self.admin_session.get('/api/v1/admin/operations/').json()
        self.assertNotIn('upload', [row['action'] for row in operations['audit']])
        preview = self.admin_session.get(CUP + 'deletion-preview/').json()
        self.assertEqual((preview['status'], preview['deletable'], preview['operational_data']),
                         ('deleted', False, 'removed'))
        self.assertEqual(self.delete().json(), body)
        self.assertEqual(len(self.feed()), len(after))

    def test_retained_copies_are_append_only(self):
        self.delete()
        copy = AuditEvent.objects.exclude(retained_id='').first()
        self.assertIsNotNone(copy)
        for change in (lambda: AuditEvent.objects.filter(pk=copy.pk).update(action='x'), copy.delete):
            with self.assertRaises(DatabaseError), transaction.atomic():
                change()

    def test_an_interrupted_deletion_is_finished_by_the_command_without_losing_history(self):
        before = self.comparable(self.feed())
        with mock.patch.object(R, 'purge_tournament', side_effect=RuntimeError('fixture stop')):
            with self.assertRaises(RuntimeError):
                self.delete()
        self.assertFalse(X.removed('cup'))
        self.assertEqual(self.rt.tournaments.store.snapshot()['tournaments']['cup']['status'], T.DELETED)
        output = io.StringIO()
        call_command('finish_tournament_deletions', stdout=output)
        self.assertEqual(json.loads(output.getvalue()), {'removed': 1, 'pending': 0, 'failed': 0})
        after = self.comparable(self.feed())
        self.assertEqual({key: value for key, value in after.items() if key in before}, before)
        self.assertTrue(all(not path.exists() for path in self.source_files()))
        again = io.StringIO()
        call_command('finish_tournament_deletions', stdout=again)
        self.assertEqual(json.loads(again.getvalue())['removed'], 0)

    def test_a_running_job_blocks_the_deletion_without_changing_anything(self):
        submission_id = sorted(self.found['submissions'])[0]
        J.enqueue_check(self.rt.flow.queue, submission_id, key='fixture-running')
        while True:
            claim = J.claim_next(self.rt.flow.queue, 'fixture-worker')
            if claim.payload.get('submission_id') == submission_id:
                break
            J.complete(self.rt.flow.queue, claim, {})
        preview = self.admin_session.get(CUP + 'deletion-preview/').json()
        self.assertFalse(preview['deletable'])
        refused = self.delete()
        self.assertEqual(refused.status_code, 409, refused.content)
        self.assertEqual(self.rt.tournaments.store.snapshot()['tournaments']['cup']['status'], T.ARCHIVED)
        self.assertTrue(all(path.is_dir() for path in self.source_files()))
        J.complete(self.rt.flow.queue, claim, {})
        self.assertEqual(self.delete().json()['operational_data'], 'removed')

    def test_only_an_admin_with_confirmation_deletes_and_only_in_allowed_states(self):
        for user in (self.org, self.a):
            self.assertEqual(self.delete(self.browser(user)).status_code, 403)
        for body in ({'confirm': False, 'reason': 'x'}, {'confirm': True, 'reason': ' '}, {'confirm': True},
                     {**BODY, 'extra': 1}):
            self.assertEqual(self.delete(body=body).status_code, 400, body)
        self.assertEqual(self.delete(path='/api/v1/tournaments/missing/').status_code, 404)
        for status in (T.RUNNING, T.COMPLETED):
            with self.rt.tournaments.store.transaction() as state:
                state['tournaments']['cup']['status'] = status
            self.assertEqual(self.delete().status_code, 409, status)
            self.assertFalse(self.admin_session.get(CUP + 'deletion-preview/').json()['deletable'])
        self.assertTrue(all(path.is_dir() for path in self.source_files()))
        self.assertFalse(AuditEvent.objects.exclude(retained_id='').exists())

    def test_a_pending_deadline_notice_is_not_delivered_after_deletion(self):
        T.extend_deadline(self.rt.tournaments, fixtures.ADM, 'other', T.SUBMISSION, time.time() + 9000,
                          'Fixture', confirm=True,
                          notice_request=T.NoticeRequest('fixture-extension', lambda: ['roster-b'], lambda: None))
        self.assertEqual(self.delete(path='/api/v1/tournaments/other/').json()['operational_data'], 'removed')
        self.assertEqual(NS.publish_deadline_notices(self.rt.tournaments, self.rt.registration,
                                                     self.rt.notifications), [])
        self.assertFalse([n for n in self.rt.notifications.store.snapshot()['notifications'].values()
                          if n['tournament_id'] == 'other'])
        self.assertEqual(T.pending_notices(self.rt.tournaments), {})
