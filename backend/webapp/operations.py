# SPDX-License-Identifier: AGPL-3.0-only
"""Admin incident triage and recovery for official worker jobs."""
import re

from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from backend.match_orchestrator import bracket as B, orchestrator as O
from backend.submission_registry import registry as R
from backend.tournament_flow import flow as F
from backend.tournaments import tournaments as T
from backend.work_queue import jobs as J
from .json_input import SafeJSONParser
from . import deletion, domain as D, results
from .models import AuditEvent
from .views import body_fields, private


def require_admin(user):
    if user is None or not user.is_active or not user.is_superuser:
        raise PermissionDenied('Admin access is required.')


def confirmed_reason(body, action):
    reason = body['reason']
    if body['confirm'] is not True:
        raise ValidationError(f'Confirm the {action} action.')
    if (not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 500
            or re.search(r'[\x00-\x1f\x7f\ud800-\udfff]', reason)):
        raise ValidationError('Enter a single-line reason of 1–500 characters.')
    return reason.strip()


def recovery_fields(request):
    fields = ('confirm', 'incident_id', 'reason')
    body = body_fields(request, fields, fields)
    incident_id = body['incident_id']
    reason = confirmed_reason(body, 'recovery')
    if not isinstance(incident_id, str) or not re.fullmatch(r'[0-9a-f]{32}', incident_id):
        raise ValidationError('Select the current incident.')
    return incident_id, reason


def open_incidents(state):
    return [incident for incident in state['incidents'] if incident['status'] == 'open']


def recovery_matches(state, tournaments):
    matches = {}
    for bracket in state.get('brackets', {}).values():
        tid = bracket.get('tournament_id')
        if tournaments.get(tid, {}).get('status') != T.RUNNING:
            continue
        for rd in bracket['rounds']:
            if rd['status'] != B.PAUSED:
                continue
            for pair in rd['matches']:
                series = state.get('series', {}).get(pair['series_id'])
                if series:
                    mid = series['games'][-1]['match_id']
                    if state['matches'][mid]['status'] == O.PAUSED:
                        matches[mid] = (bracket['id'], tid, rd['number'], series['id'])
    return matches


def can_revive(job, tournaments, matches, submissions):
    if job['kind'] == J.CHECK_SUBMISSION:
        record = submissions.get(job['payload']['submission_id'], {})
        return tournaments.get(record.get('tournament_id'), {}).get('status') in (T.OPEN, T.RUNNING)
    if job['kind'] == J.RUN_ROUND:
        bracket = matches.get('brackets', {}).get(job['payload']['bracket_id'], {})
        number = job['payload']['round_no']
        rounds = bracket.get('rounds', ())
        return (tournaments.get(bracket.get('tournament_id'), {}).get('status') == T.RUNNING
                and 1 <= number <= len(rounds) and rounds[number - 1]['status'] == B.RUNNING)
    return False


def replay_closable(incident):
    """The purge retry resolves its own incident; nothing resolves the other replay incidents."""
    return incident['incident_type'] != 'purge_failed'


def job_closable(incident, queue, tournaments, matches, submissions):
    """A dead job that can still be revived keeps its incident, which revival needs."""
    job = queue['jobs'].get(incident['job_id'])
    return job is None or not can_revive(job, tournaments, matches, submissions)


@api_view(['GET'])
def operations(request):
    require_admin(request.user)
    rt = D.runtime()
    match_state = rt.flow.store.snapshot()
    queue_state = rt.flow.queue.store.snapshot()
    tournaments = rt.tournaments.store.snapshot()['tournaments']
    recoverable = recovery_matches(match_state, tournaments)
    submissions = rt.flow.registry.store.snapshot()['submissions']
    incidents, queue_incidents = [], {}
    for kind, state in (('matches', match_state), ('queue', queue_state), ('replays', rt.vault.index.snapshot()),
                        ('submissions', R.FileIncidents(rt.flow.registry).snapshot())):
        for incident in open_incidents(state):
            item = {'source': kind, **{k: incident.get(k) for k in (
                'id', 'incident_type', 'job_id', 'match_id', 'submission_id', 'tournament_id', 'attempt_count',
                'alerted_admin_at')}}
            if kind == 'matches' and (target := recoverable.get(incident.get('match_id'))):
                item.update(can_resume=True, tournament_id=target[1], round_number=target[2])
            elif kind == 'queue':
                queue_incidents[incident['job_id']] = incident['id']
                item['can_close'] = job_closable(incident, queue_state, tournaments, match_state, submissions)
            elif kind == 'replays':
                item['can_close'] = replay_closable(incident)
            elif kind == 'submissions':
                item['can_close'] = True
            incidents.append(item)
    dead_jobs = []
    for job in queue_state['jobs'].values():
        if job['status'] != J.DEAD:
            continue
        item = {key: job[key] for key in ('id', 'kind', 'failures')}
        if job['id'] in queue_incidents and can_revive(job, tournaments, match_state, submissions):
            item['revive_incident_id'] = queue_incidents[job['id']]
        dead_jobs.append(item)
    return private({'status': rt.status(), 'incidents': incidents, 'dead_jobs': dead_jobs,
                    'account_deletions': deletion.operations_summary(rt),
                    'audit': [{'action': a.action, 'tournament_id': a.tournament_id,
                               'created_at': a.created_at.isoformat(), 'detail': a.detail}
                              for a in AuditEvent.objects.filter(retained_id='').order_by('-pk')[:100]]})


@api_view(['POST'])
@parser_classes([SafeJSONParser])
def recover(request, target, operation):
    require_admin(request.user)
    incident_id, reason = recovery_fields(request)
    with transaction.atomic():
        user = get_user_model().objects.select_for_update().filter(pk=request.user.pk).first()
        require_admin(user)
        rt = D.runtime()
        matches = rt.flow.store.snapshot()
        tournaments = rt.tournaments.store.snapshot()['tournaments']
        try:
            if operation == 'resume':
                results.locate_match(matches, target)
                scope = recovery_matches(matches, tournaments).get(target)
                if scope is None:
                    raise F.FlowError('The game is no longer paused in a running tournament.')
                bracket_id, _, round_number, series_id = scope
                result = F.resume_round_match(rt.flow, bracket_id, round_number, series_id, target,
                                              str(user.pk), incident_id, reason)
            else:
                job = rt.flow.queue.store.snapshot()['jobs'].get(target)
                if job is None:
                    raise NotFound()
                submissions = rt.flow.registry.store.snapshot()['submissions']
                if not can_revive(job, tournaments, matches, submissions):
                    raise F.FlowError('The associated tournament work is no longer eligible for revival.')
                job = J.revive(rt.flow.queue, target, str(user.pk), incident_id=incident_id, reason=reason)
                result = {'job_id': job['id'], 'status': job['status']}
        except J.NotFound as exc:
            raise NotFound() from exc
        except (B.BracketError, F.FlowError, O.OrchestratorError, J.QueueError) as exc:
            return private({'error': {'message': str(exc)}}, 409)
    return private(result)


@api_view(['POST'])
@parser_classes([SafeJSONParser])
def close(request, target):
    require_admin(request.user)
    fields = ('confirm', 'reason')
    reason = confirmed_reason(body_fields(request, fields, fields), 'close')
    with transaction.atomic():
        user = get_user_model().objects.select_for_update().filter(pk=request.user.pk).first()
        require_admin(user)
        rt = D.runtime()
        queue = rt.flow.queue.store.snapshot()
        matches = rt.flow.store.snapshot()
        tournaments = rt.tournaments.store.snapshot()['tournaments']
        submissions = rt.flow.registry.store.snapshot()['submissions']

        def known(state):
            return any(incident['id'] == target for incident in state['incidents'])

        files = R.FileIncidents(rt.flow.registry)
        if known(files.snapshot()):
            store, allowed = files, lambda incident: True
        elif known(rt.vault.index.snapshot()):
            store, allowed = rt.vault.index, replay_closable
        elif known(queue):
            store = rt.flow.queue.store

            def allowed(incident):
                return job_closable(incident, queue, tournaments, matches, submissions)
        elif known(matches):
            return private({'error': {'message': 'Match incidents close through recovery or the scheduler.'}}, 409)
        else:
            raise NotFound()
        try:
            O.close_incident(store, target, str(user.pk), reason, allowed=allowed)
        except O.OrchestratorError as exc:
            return private({'error': {'message': str(exc)}}, 409)
    return private({'incident_id': target, 'status': 'resolved'})
