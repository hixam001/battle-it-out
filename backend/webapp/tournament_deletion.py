# SPDX-License-Identifier: AGPL-3.0-only
"""Permanent tournament deletion that keeps the audit history (BIO-609, SRD-069, FLOW-08, CN-150/154).

An Admin confirms with a reason. The record is marked deleted, the audit entries that live in operational records
are copied into the append-only audit table, and only then are the records and files removed. Every step can be
repeated: an interrupted or waiting deletion is finished by repeating the request or by
`finish_tournament_deletions`. There is no undo.
"""
import hashlib
import shutil
import time

from django.db import connection, transaction
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound, ValidationError

from backend.match_orchestrator import bracket as B
from backend.notifications import notifications as N
from backend.registration import registration as G
from backend.submission_registry import registry as R
from backend.tournaments import tournaments as T
from backend.work_queue import jobs as J
from . import assignment_store as A, audit, domain as D
from .assignments import require_admin
from .models import AuditEvent, Dispute, OrganizerAssignment
from .tournament_lifecycle import StateConflict
from .views import body_fields, private, text

COMPLETE = 'tournament_data_removed'
# The states the tournament library refuses to delete.
BLOCKED = {T.RUNNING: 'A running tournament cannot be deleted.',
           T.COMPLETED: 'Archive the completed tournament before deleting it.'}


def removed(tid):
    return AuditEvent.objects.filter(tournament_id=tid, action=COMPLETE, retained_id='').exists()


def inventory(rt, tid):
    """The operational records that still belong to a tournament."""
    submissions = {sid for sid, rec in rt.flow.registry.store.snapshot()['submissions'].items()
                   if rec['tournament_id'] == tid}
    matches = B.tournament_records(rt.flow.store.snapshot(), tid)
    jobs = jobs_for(rt, submissions, matches['brackets'])
    now = time.time()
    running = sum(job['status'] == J.RUNNING and bool(job['claim']) and job['claim']['expires'] > now
                  for job in jobs.values())
    return {'submissions': submissions, **matches, 'jobs': set(jobs), 'running_jobs': running}


def jobs_for(rt, submissions, brackets):
    return {job['id']: job for job in rt.flow.queue.store.snapshot()['jobs'].values()
            if job['payload'].get('submission_id') in submissions or job['payload'].get('bracket_id') in brackets}


def counts(rt, tid, found):
    roster = rt.registration.store.snapshot()['tournaments'].get(tid, {})
    notices = rt.notifications.store.snapshot()['notifications'].values()
    return {
        'roster_entries': len(roster.get('entries', {})),
        'submissions': len(found['submissions']),
        'matches': len(found['matches']),
        'notifications': sum(notice['tournament_id'] == tid for notice in notices),
        'jobs': len(found['jobs']),
        'organizer_assignments': OrganizerAssignment.objects.filter(tournament_id=tid, active=True).count(),
        'disputes_kept': Dispute.objects.filter(tournament_id=tid).count(),
    }


def record_of(rt, tid):
    record = rt.tournaments.store.snapshot()['tournaments'].get(tid)
    if record is None:
        raise NotFound()
    return record


@api_view(['GET'])
def preview(request, tid):
    require_admin(request.user)
    rt = D.runtime()
    record = record_of(rt, tid)
    found = inventory(rt, tid)
    blocker = BLOCKED.get(record['status'])
    if blocker is None and found['running_jobs']:
        blocker = 'A worker is running a job for this tournament. Try again when it finishes.'
    return private({
        'tournament_id': tid, 'status': record['status'], 'deletable': blocker is None and not removed(tid),
        'blocked_reason': blocker, 'operational_data': 'removed' if removed(tid) else 'present',
        'counts': counts(rt, tid, found),
    })


def delete(request, tid):
    """`DELETE /tournaments/{id}/`, routed by the tournament view."""
    require_admin(request.user)
    body = body_fields(request, ('confirm', 'reason'), ('confirm', 'reason'))
    if body['confirm'] is not True:
        raise ValidationError('Confirm the permanent deletion.')
    reason = text(body, 'reason', 500)
    rt = D.runtime()
    record = record_of(rt, tid)
    if record['status'] != T.DELETED and inventory(rt, tid)['running_jobs']:
        # Checked before the irreversible step, so a refusal changes nothing.
        raise StateConflict('A worker is running a job for this tournament. Try again when it finishes.')
    try:
        outcome = T.delete(rt.tournaments, R.Actor(str(request.user.pk), 'admin'), tid, reason, confirm=True)
    except T.Conflict as exc:
        raise StateConflict(str(exc)) from exc
    except T.Invalid as exc:
        raise ValidationError(str(exc)) from exc
    state = finish(tid, str(request.user.pk))
    return private({'status': T.DELETED, 'audit_event_id': f'tournament-{outcome["audit_event_id"]}',
                    'operational_data': state})


def preserve_audit(rt, tid):
    """Copy the entries whose records are about to go. Committed before anything is removed; repeatable."""
    viewer = R.Actor('system', 'admin')
    copies = [AuditEvent(
        actor_id_text=item.get('actor_id', ''), tournament_id=tid, action=item['action'], detail=item['detail'],
        retained_source=item['source'], retained_id=item['id'], occurred_at=key[0],
    ) for key, item in audit.record_backed_rows(rt, viewer, tid)]
    AuditEvent.objects.bulk_create(copies, ignore_conflicts=True)


def finish(tid, actor):
    """Remove the operational data of a tournament already marked deleted. Returns `removed` or `pending`."""
    rt = D.runtime()
    if record_of(rt, tid)['status'] != T.DELETED:
        raise StateConflict('Only a deleted tournament has its data removed.')
    if removed(tid):
        return 'removed'
    found = inventory(rt, tid)
    if found['running_jobs']:
        return 'pending'
    preserve_audit(rt, tid)
    if J.remove(rt.flow.queue, found['jobs'])['running']:
        return 'pending'
    admin = R.Actor(actor, 'admin')
    files = rt.config.data_dir
    for match_id in found['matches']:
        (files / 'live' / (match_id + '.json')).unlink(missing_ok=True)
        _remove_folder(files / 'out' / 'matches' / match_id)
    for submission_id in found['submissions']:
        _remove_folder(files / 'out' / 'checks' / submission_id)
    _remove_folder(rt.vault.root / tid)
    B.purge_tournament(rt.flow.store, tid)
    R.purge_tournament(rt.flow.registry, admin, tid, confirm=True)
    # Maintenance may have queued a lost check again while the files were going.
    if J.remove(rt.flow.queue, set(jobs_for(rt, found['submissions'], found['brackets'])))['running']:
        return 'pending'
    G.purge_tournament(rt.registration, admin, tid, confirm=True)
    N.purge_tournament(rt.notifications, rt.registration, admin, tid, confirm=True)
    with transaction.atomic():
        _lock(tid)
        for assignment in OrganizerAssignment.objects.filter(tournament_id=tid, active=True):
            A.revoke(A.lock_revision(tid), assignment, actor, 'Tournament permanently deleted')
        if not removed(tid):
            AuditEvent.objects.create(actor_id_text=actor, tournament_id=tid, action=COMPLETE, detail={})
    return 'removed'


def _lock(tid):
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)',
                       [int(hashlib.sha256(('delete\0' + tid).encode()).hexdigest()[:15], 16)])


def _remove_folder(path):
    if path.is_symlink():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)
