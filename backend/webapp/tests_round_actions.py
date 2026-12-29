# SPDX-License-Identifier: AGPL-3.0-only
"""Session-scoped map selection, bracket generation and round start."""
import json
from unittest.mock import patch

from django.test import Client, TestCase, override_settings

from backend.match_orchestrator import bracket as B, maps as M
from backend.match_orchestrator import orchestrator as O, replays as P
from backend.match_orchestrator.store import JsonFileStore, StoreUnavailable
from backend.match_orchestrator.tests.test_maps import ENGINE, FILES, GOOD, make_jar
from backend.match_orchestrator.tests.test_tiebreak import PLATFORM, won
from backend.notifications import notifications as N
from backend.registration import registration as G
from backend.submission_registry import registry as R
from backend.tournaments import tournaments as T
from backend.work_queue import jobs as J
from backend.work_queue.handlers import run_round_handler
from backend.work_queue.worker import Worker
from .models import OrganizerAssignment
from .tests import BOT, FeatureAPI, verdict


class RoundActionsAPI(TestCase):
    @classmethod
    def setUpTestData(cls):
        FeatureAPI.setUpTestData.__func__(cls)

    def setUp(self):
        fixture = FeatureAPI()
        fixture.a = self.a
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.rt = fixture.rt
        # The shared fixture plays its cup directly, leaving the corresponding
        # job in the queue. Settle it before testing other rounds with a worker.
        J.complete(self.rt.flow.queue, J.claim_next(self.rt.flow.queue, 'fixture-worker'), {})
        self.tid = 'staff-draw'
        self.prefix = f'/api/v1/tournaments/{self.tid}/'
        OrganizerAssignment.objects.create(user=self.org, tournament_id=self.tid)
        fixture.make_cup(self.tid, fixture.now + 1000, fixture.now + 2000)
        fixture.register(self.tid, [('a', 'draw-a'), ('b', 'draw-b'), ('c', 'draw-c')])
        for person, team in [('roster-a', 'draw-a'), ('roster-b', 'draw-b')]:
            upload = self.upload(person, team, person)
            claim = R.claim_check(self.rt.flow.registry, upload['id'])
            R.record_verdict(self.rt.flow.registry, claim, verdict(BOT))
        jar = make_jar(fixture.root / 'fixture.jar', FILES)
        M.create_pool(self.rt.flow.store, 'staff-pool', M.load_engine_maps(jar), ENGINE, **GOOD)
        configured = override_settings(BIO_ENGINE_JAR=jar)
        configured.enable()
        self.addCleanup(configured.disable)

    def upload(self, person, team, key):
        actor = G.actor_for(self.rt.registration, person)
        return R.submit(self.rt.flow.registry, actor, team, self.tid, 'bot.py', BOT,
                        idempotency_key=key, deadline_at=self.fixture.now + 2000)

    def session(self, user):
        client = Client(enforce_csrf_checks=True)
        client.force_login(user)
        client.csrftoken = client.get('/api/v1/auth/session/').json()['csrf']
        return client

    def send(self, who, operation, message, *, method='POST', csrf=True):
        return who.generic(method, self.prefix + operation, json.dumps(message),
                           content_type='application/json', **({'HTTP_X_CSRFTOKEN': who.csrftoken} if csrf else {}))

    def tournament(self):
        return self.rt.tournaments.store.snapshot()['tournaments'][self.tid]

    def select(self, client):
        body = {'map_pool_id': 'staff-pool', 'expected_version': self.tournament()['version']}
        response = self.send(client, 'map-pool/', body, method='PUT')
        self.assertEqual(response.status_code, 200, response.content)
        return body

    def close_window(self):
        with self.rt.tournaments.store.transaction() as state:
            deadlines = state['tournaments'][self.tid]['deadlines']
            deadlines[T.REGISTRATION] = self.fixture.now - 2
            deadlines[T.SUBMISSION] = self.fixture.now - 1

    def draw(self, client):
        return self.send(client, 'bracket/generate/', {'confirm': True})

    def jobs(self):
        return [job for job in J.list_jobs(self.rt.flow.queue) if job['payload'].get('bracket_id') == self.tid]

    def test_map_selection_uses_scope_revisions_and_deadlines(self):
        organizer = self.session(self.org)
        available = organizer.get(self.prefix+'map-pool/')
        self.assertEqual(available.status_code, 200)
        self.assertIn('staff-pool', [item['id'] for item in available.json()['items']])
        saved = self.select(organizer)
        self.assertEqual(self.tournament()['map_pool_id'], 'staff-pool')
        self.assertEqual(self.send(organizer, 'map-pool/', saved, method='PUT').status_code, 409)
        participant = self.session(self.a)
        self.assertEqual(participant.get(self.prefix+'map-pool/').status_code, 403)
        self.assertEqual(self.send(participant, 'map-pool/', saved, method='PUT').status_code, 403)
        self.close_window()
        saved['expected_version'] = self.tournament()['version']
        self.assertEqual(self.send(organizer, 'map-pool/', saved, method='PUT').status_code, 409)

    def test_draw_refuses_early_unconfirmed_or_missing_catalogue_without_pinning(self):
        organizer = self.session(self.org)
        self.select(organizer)
        self.assertEqual(self.draw(organizer).status_code, 409)
        self.assertEqual(self.send(organizer, 'bracket/generate/', {'confirm': 1}).status_code, 400)
        self.close_window()
        with override_settings(BIO_ENGINE_JAR=None):
            self.assertEqual(self.draw(organizer).status_code, 503)
        self.assertNotIn(self.tid, self.rt.flow.registry.store.snapshot()['pins'])

    def test_pending_checks_and_changed_maps_refuse_without_pinning(self):
        organizer = self.session(self.org)
        self.select(organizer)
        changed = make_jar(self.fixture.root / 'changed.jar', {**FILES, GOOD['play'][0]: b'changed'})
        self.upload('roster-a', 'draw-a', 'unfinished-check')
        self.close_window()
        with override_settings(BIO_ENGINE_JAR=changed):
            response = self.draw(organizer)
        self.assertEqual(response.status_code, 409)
        self.assertIn('map pool', response.json()['error']['message'])
        response = self.draw(organizer)
        self.assertEqual(response.status_code, 409)
        self.assertIn('pending submission', response.json()['error']['message'])
        self.assertNotIn(self.tid, self.rt.flow.registry.store.snapshot()['pins'])

    def test_staff_can_draw_without_a_check_that_stopped_but_not_without_one_that_runs(self):
        organizer = self.session(self.org)
        self.select(organizer)
        queue = self.rt.flow.queue
        uploads = [self.upload('roster-c', 'draw-c', 'stopped-check'), self.upload('roster-a', 'draw-a', 'late-check')]
        stopped, running = [J.enqueue_check(queue, upload['id']) for upload in uploads]
        self.close_window()
        skip = {'confirm': True, 'skip_stopped_checks': True}

        def give_up(job):
            claim = J.claim_next(queue, 'check-worker', kinds=(J.CHECK_SUBMISSION,))
            self.assertEqual(claim.job_id, job['id'])
            J.fail(queue, claim, 'no result', permanent=True)

        give_up(stopped)
        response = self.send(organizer, 'bracket/generate/', skip)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['error']['details'], {'waiting_teams': ['draw-a'], 'stopped_teams': []})
        give_up(running)
        response = self.draw(organizer)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['error']['details'],
                         {'waiting_teams': [], 'stopped_teams': ['draw-a', 'draw-c']})
        self.assertNotIn(self.tid, self.rt.flow.registry.store.snapshot()['pins'])
        self.assertEqual(self.send(organizer, 'bracket/generate/', {**skip, 'skip_stopped_checks': 1}).status_code, 400)
        drawn = self.send(organizer, 'bracket/generate/', skip)
        self.assertEqual(drawn.status_code, 200, drawn.content)
        self.assertEqual(drawn.json()['excluded'], ['draw-c'])
        self.assertEqual(self.rt.flow.registry.store.snapshot()['pins'][self.tid]['teams']['draw-a'], 'draw-a-v1')

    def test_draw_stores_one_bracket_and_notices_without_starting_rounds(self):
        organizer = self.session(self.org)
        self.select(organizer)
        self.close_window()
        drawn = self.draw(organizer)
        self.assertEqual(drawn.status_code, 200, drawn.content)
        self.assertEqual(drawn.json()['excluded'], ['draw-c'])
        self.assertEqual(drawn.json()['bracket']['rounds'][0]['status'], B.READY)
        self.assertEqual(self.tournament()['status'], T.RUNNING)
        self.assertEqual(self.draw(organizer).json(), drawn.json())
        inbox = N.list_notifications(self.rt.notifications, R.Actor('roster-c', 'participant'))
        self.assertEqual(inbox['total'], 1)
        self.assertEqual(self.jobs(), [])

    def test_round_start_uses_confirmation_csrf_current_scope_and_one_job(self):
        admin = self.session(self.admin)
        organizer = self.session(self.org)
        self.select(organizer)
        self.close_window()
        self.assertEqual(self.draw(admin).status_code, 200)
        start = 'rounds/1/start/'
        body = {'confirm': True, 'idempotency_key': 'start-round'}
        self.assertEqual(self.send(organizer, start, body, csrf=False).status_code, 403)
        self.assertEqual(self.send(self.session(self.a), start, body).status_code, 403)
        response = self.send(organizer, start, body)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.send(organizer, start, body).json(), response.json())
        self.assertEqual(self.send(organizer, 'rounds/2/start/', body).status_code, 409)
        self.assertEqual(self.send(admin, start, {'confirm': True, 'idempotency_key': 'admin-retry'}).json(), response.json())
        self.assertEqual(len(self.jobs()), 1)
        OrganizerAssignment.objects.filter(user=self.org, tournament_id=self.tid).update(active=False)
        self.assertEqual(self.send(organizer, start, body).status_code, 404)

    def test_paused_round_requires_confirmed_admin_recovery_and_preserves_pinned_game(self):
        organizer = self.session(self.org)
        self.select(organizer)
        self.close_window()
        self.assertEqual(self.draw(organizer).status_code, 200)
        B.start_round(self.rt.flow.store, self.tid, 1, 'fixture-organizer')
        outcome = B.run_round(self.rt.flow.store, self.tid, 1, lambda context: PLATFORM, sleep=lambda seconds: None)
        self.assertEqual(outcome['status'], B.PAUSED)
        body = {'confirm': True, 'idempotency_key': 'paused-round'}
        self.assertEqual(self.send(organizer, 'rounds/1/start/', body).status_code, 409)
        self.assertEqual(self.jobs(), [])

        admin = self.session(self.admin)
        base = '/api/v1/admin/operations/'
        incident, = admin.get(base).json()['incidents']
        mid = incident['match_id']
        path = f'{base}matches/{mid}/resume/'
        self.assertTrue(incident['can_resume'])
        self.assertEqual((incident['tournament_id'], incident['round_number']), (self.tid, 1))
        body = {'confirm': True, 'incident_id': incident['id'], 'reason': 'Restored the worker runtime.'}
        self.assertEqual(organizer.post(path, body, content_type='application/json',
                                        HTTP_X_CSRFTOKEN=organizer.csrftoken).status_code, 403)
        self.assertEqual(admin.post(path, body, content_type='application/json').status_code, 403)

        def recover(data):
            return admin.post(path, data, content_type='application/json', HTTP_X_CSRFTOKEN=admin.csrftoken)

        self.assertEqual(recover({**body, 'confirm': False}).status_code, 400)
        self.assertEqual(recover({**body, 'incident_id': '0' * 32}).status_code, 409)
        original = self.rt.flow.store.snapshot()
        existing_job = J.enqueue_round(self.rt.flow.queue, self.tid, 1)
        self.assertEqual(recover(body).status_code, 409)
        self.assertEqual(self.rt.flow.store.snapshot(), original)
        worker = Worker(self.rt.flow.queue, {J.RUN_ROUND: run_round_handler(self.rt.flow.store, lambda _: won('A'))})
        self.assertEqual(worker.run_once()['job'], existing_job['id'])

        save = JsonFileStore._save

        def fail_match_save(store, state):
            if store.path == self.rt.flow.store.path:
                raise StoreUnavailable('Fixture interrupted match commit')
            save(store, state)

        with patch.object(JsonFileStore, '_save', fail_match_save):
            self.assertEqual(recover(body).status_code, 503)
        self.assertEqual(worker.run_once()['outcome'], J.DONE)
        self.assertEqual(self.rt.flow.store.snapshot(), original)

        response = recover(body)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['status'], O.RETRY_QUEUED)
        self.assertEqual(recover(body).status_code, 409)
        self.assertEqual(worker.run_once()['job'], response.json()['job_id'])
        self.assertIsNone(worker.run_once())
        finished = self.rt.flow.store.snapshot()
        initial_match, final_match = original['matches'][mid], finished['matches'][mid]
        for field in ('submission_a', 'submission_b', 'map'):
            self.assertEqual(final_match[field], initial_match[field])
        self.assertEqual(final_match['attempts'][:-1], initial_match['attempts'])
        self.assertEqual(final_match['status'], O.COMPLETED)
        self.assertEqual(sum(event['event'] == 'advanced' for event in finished['brackets'][self.tid]['history']), 1)
        audit = admin.get('/api/v1/admin/audit-logs/').json()['items']
        resolution, = [item for item in audit if item['action'] == 'incident_resolved']
        self.assertEqual((resolution['actor_id'], resolution['detail']['resolution_reason']),
                         (str(self.admin.pk), body['reason']))

    def test_dead_job_revival_uses_current_incident_and_preserves_queue_identity(self):
        organizer = self.session(self.org)
        self.select(organizer)
        self.close_window()
        self.assertEqual(self.draw(organizer).status_code, 200)
        B.start_round(self.rt.flow.store, self.tid, 1, 'fixture-organizer')
        queue = self.rt.flow.queue
        job = J.enqueue_round(queue, self.tid, 1)
        J.fail(queue, J.claim_next(queue, 'fixture-worker'), 'Fixture failure', permanent=True)
        admin = self.session(self.admin)
        base = '/api/v1/admin/operations/'
        path = f'{base}jobs/{job["id"]}/revive/'
        dead, = admin.get(base).json()['dead_jobs']
        body = {'confirm': True, 'reason': 'Restored engine access.', 'incident_id': dead['revive_incident_id']}

        def revive(data):
            return admin.post(path, data, content_type='application/json', HTTP_X_CSRFTOKEN=admin.csrftoken)

        self.assertEqual(revive({**body, 'reason': '   '}).status_code, 400)
        self.assertEqual(revive(body).json(), {'job_id': job['id'], 'status': J.QUEUED})
        revived, = self.jobs()
        self.assertEqual((revived['key'], revived['attempts'], revived['failures']), (job['key'], 1, 0))
        J.fail(queue, J.claim_next(queue, 'fixture-worker'), 'A later failure', permanent=True)
        self.assertEqual(revive(body).status_code, 409)
        dead, = admin.get(base).json()['dead_jobs']
        self.assertNotEqual(dead['revive_incident_id'], body['incident_id'])
        self.assertEqual(revive({**body, 'incident_id': dead['revive_incident_id']}).status_code, 200)

    def test_admin_closes_only_incidents_that_nothing_else_resolves(self):
        organizer = self.session(self.org)
        self.select(organizer)
        self.close_window()
        self.assertEqual(self.draw(organizer).status_code, 200)
        B.start_round(self.rt.flow.store, self.tid, 1, 'fixture-organizer')
        queue = self.rt.flow.queue
        J.enqueue_round(queue, self.tid, 1)
        J.fail(queue, J.claim_next(queue, 'fixture-worker'), 'Fixture failure', permanent=True)
        P.register_from_result(self.rt.vault, self.tid, 'lost-game', {'replay': '/nonexistent/lost.bc26'})
        with self.rt.vault.index.transaction() as state:
            P._incident(state, 'purge_failed', self.tid, None, 'Fixture purge failure', 0)
        admin = self.session(self.admin)
        base = '/api/v1/admin/operations/'
        listed = {item['incident_type']: item for item in admin.get(base).json()['incidents']}
        self.assertEqual({kind: item['can_close'] for kind, item in listed.items()},
                         {'job_dead': False, 'replay_unavailable': True, 'purge_failed': False})
        body = {'confirm': True, 'reason': 'The source file is gone for good.'}

        def close(incident_id, data=body, session=admin):
            return session.post(f'{base}incidents/{incident_id}/close/', data, content_type='application/json',
                                HTTP_X_CSRFTOKEN=session.csrftoken)

        lost = listed['replay_unavailable']['id']
        self.assertEqual(close(lost, session=organizer).status_code, 403)
        self.assertEqual(close(lost, {**body, 'confirm': False}).status_code, 400)
        self.assertEqual(close(lost, {**body, 'reason': ' '}).status_code, 400)
        self.assertEqual(close('0' * 32).status_code, 404)
        for kind in ('job_dead', 'purge_failed'):
            self.assertEqual(close(listed[kind]['id']).status_code, 409, kind)
        replays = self.rt.vault.index.snapshot()['replays']
        self.assertEqual(close(lost).json(), {'incident_id': lost, 'status': 'resolved'})
        self.assertEqual(close(lost).status_code, 409)
        self.assertEqual(self.rt.vault.index.snapshot()['replays'], replays)

        # Once the tournament can no longer run the round, its dead job cannot be revived and may be closed.
        with self.rt.tournaments.store.transaction() as state:
            state['tournaments'][self.tid]['status'] = T.ARCHIVED
        self.assertEqual(close(listed['job_dead']['id']).status_code, 200)
        snapshot = admin.get(base).json()
        self.assertEqual([item['incident_type'] for item in snapshot['incidents']], ['purge_failed'])
        self.assertEqual(snapshot['status']['open_incidents'], 1)
        resolutions = [item for item in admin.get('/api/v1/admin/audit-logs/').json()['items']
                       if item['action'] == 'incident_resolved']
        self.assertEqual([(item['actor_id'], item['detail']['resolution_reason']) for item in resolutions],
                         [(str(self.admin.pk), body['reason'])] * 2)

    def test_a_damaged_submission_file_reaches_operations_and_can_be_closed(self):
        with self.rt.flow.registry.store.transaction() as state:
            state['incidents'].append({'at': '2026-12-08T00:00:00Z', 'kind': 'submission_file_damaged',
                                       'submission_id': 'ta-v9', 'team_id': 'ta', 'tournament_id': self.tid,
                                       'detail': 'private-diagnostic', 'alerted': False})
        admin = self.session(self.admin)
        base = '/api/v1/admin/operations/'
        response = admin.get(base)
        item, = response.json()['incidents']
        self.assertEqual((item['source'], item['submission_id'], item['can_close']), ('submissions', 'ta-v9', True))
        self.assertNotIn('private-diagnostic', response.content.decode())
        closed = admin.post(f"{base}incidents/{item['id']}/close/", {'confirm': True, 'reason': 'Team re-uploaded.'},
                            content_type='application/json', HTTP_X_CSRFTOKEN=admin.csrftoken)
        self.assertEqual(closed.status_code, 200, closed.content)
        self.assertEqual(admin.get(base).json()['incidents'], [])

    def test_round_start_can_retry_after_restoring_the_pinned_maps(self):
        organizer = self.session(self.org)
        self.select(organizer)
        self.close_window()
        self.assertEqual(self.draw(organizer).status_code, 200)
        changed = make_jar(self.fixture.root / 'changed.jar', {**FILES, GOOD['play'][0]: b'changed'})
        start = 'rounds/1/start/'
        body = {'confirm': True, 'idempotency_key': 'start-after-map-repair'}

        with override_settings(BIO_ENGINE_JAR=changed):
            response = self.send(organizer, start, body)
        self.assertEqual(response.status_code, 409, response.content)
        self.assertIn('pinned map pool', response.json()['error']['message'])
        with override_settings(BIO_ENGINE_JAR=None):
            self.assertEqual(self.send(organizer, start, body).status_code, 503)
        self.assertEqual(B.get_bracket(self.rt.flow.store, self.tid)['rounds'][0]['status'], B.READY)
        self.assertEqual(self.jobs(), [])

        self.assertEqual(self.send(organizer, start, body).status_code, 200)
        self.assertEqual(len(self.jobs()), 1)
