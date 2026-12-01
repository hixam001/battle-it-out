# SPDX-License-Identifier: AGPL-3.0-only
"""Participant account deletion: request, cancel and execution (BIO-608, SRD-065..067, FLOW-07).

A request waits while the participant's team is competing, or while they captain a team nobody else can lead
(an open decision, DEC-07). `process_account_deletions` executes eligible requests: roster entries and the
personal inbox are removed, and the account is anonymised. Results, brackets and audit records keep only
pseudonymous identifiers.
"""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser

from backend.notifications import notifications as N
from backend.registration import registration as G
from . import domain as D
from .models import AccountDeletion, AccountVerification, AuditEvent, Identity, Receipt
from .views import body_fields, private

UNFINISHED = (AccountDeletion.PENDING, AccountDeletion.EXECUTING)
OPERATIONS_LIMIT = 500


def eliminated_teams(rt):
    """A predicate over the official brackets: has this team lost a recorded match?"""
    lost = set()
    for bracket in rt.flow.store.snapshot().get('brackets', {}).values():
        for rd in bracket['rounds']:
            for match in rd['matches']:
                if match['winner'] is not None and not match['bye']:
                    lost.add((bracket.get('tournament_id'), match['b'] if match['winner'] == match['a'] else match['a']))
    return lambda tid, team: (tid, team) in lost


def blockers(rt, user, eliminated=None):
    identity = Identity.objects.filter(user=user, role='participant').first()
    if identity is None or not identity.roster_user_id:
        return {'competing': [], 'no_successor': []}
    return G.removal_blockers(rt.registration, identity.roster_user_id,
                              eliminated=eliminated or eliminated_teams(rt))


def waiting_status(waiting):
    return 'queued' if waiting['competing'] else 'held' if waiting['no_successor'] else 'scheduled'


def operations_summary(rt):
    """Unfinished requests for the Admin: counts by what each is waiting for, and the held ones by account ID."""
    records = list(AccountDeletion.objects.filter(status__in=UNFINISHED).select_related('user')
                   .order_by('requested_at', 'pk')[:OPERATIONS_LIMIT + 1])
    counts = {'scheduled': 0, 'queued': 0, 'held': 0, 'executing': 0}
    held, eliminated = [], eliminated_teams(rt) if records else None
    for record in records[:OPERATIONS_LIMIT]:
        if record.status == AccountDeletion.EXECUTING:
            counts['executing'] += 1
            continue
        waiting = blockers(rt, record.user, eliminated)
        status = waiting_status(waiting)
        counts[status] += 1
        if status == 'held':
            held.append({'user_id': str(record.user_id), 'requested_at': record.requested_at.isoformat(),
                         'teams_without_successor': waiting['no_successor']})
    return {**counts, 'held_requests': held, 'truncated': len(records) > OPERATIONS_LIMIT}


def require_participant(user):
    identity = Identity.objects.filter(user=user).first()
    if user.is_superuser or user.is_staff or (identity and identity.role != 'participant'):
        raise PermissionDenied('Account deletion requests are for participant accounts.')


def view_of(record):
    if record is None:
        return {'status': 'none'}
    if record.status != AccountDeletion.PENDING:
        return {'status': record.status, 'requested_at': record.requested_at.isoformat(), 'can_cancel': False}
    waiting = blockers(D.runtime(), record.user)
    return {'status': waiting_status(waiting), 'requested_at': record.requested_at.isoformat(), 'can_cancel': True,
            'competing_tournaments': waiting['competing'],
            'teams_without_successor': waiting['no_successor']}


@api_view(['GET', 'POST', 'DELETE'])
@parser_classes([JSONParser])
def request_view(request):
    require_participant(request.user)
    if request.method == 'GET':
        return private(view_of(AccountDeletion.objects.filter(user=request.user, status__in=UNFINISHED).first()))
    if request.method == 'POST' and body_fields(request, ('confirm',), ('confirm',))['confirm'] is not True:
        raise ValidationError('Confirm the deletion request.')
    with transaction.atomic():
        user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
        require_participant(user)
        record = AccountDeletion.objects.select_for_update().filter(user=user, status__in=UNFINISHED).first()
        if request.method == 'POST':
            if record is None:
                record = AccountDeletion.objects.create(user=user)
                audit(user.pk, 'account_deletion_requested')
            return private(view_of(record))
        if record is None or record.status != AccountDeletion.PENDING:
            return private({'error': {'message': 'There is no deletion request that can be cancelled.'}}, 409)
        finish(record, AccountDeletion.CANCELLED)
        audit(user.pk, 'account_deletion_cancelled')
    return private({'status': AccountDeletion.CANCELLED})


def audit(user_id, action, actor=None):
    AuditEvent.objects.create(actor_id_text=actor or str(user_id), tournament_id='', action=action,
                              detail={'user_id': str(user_id)})


def finish(record, status):
    record.status, record.finished_at = status, timezone.now()
    record.save(update_fields=['status', 'finished_at'])


def execute(record_id):
    """Carry out one request if nothing blocks it. Returns `executed`, `queued`, `held` or `skipped`.

    The request is marked executing before anything is removed, so it can no longer be cancelled, and every step
    can be repeated after an interruption."""
    rt = D.runtime()
    with transaction.atomic():
        record = AccountDeletion.objects.select_for_update().filter(pk=record_id, status__in=UNFINISHED).first()
        if record is None:
            return 'skipped'
        user = get_user_model().objects.select_for_update().get(pk=record.user_id)
        if record.status == AccountDeletion.PENDING:
            waiting = blockers(rt, user)
            if waiting['competing'] or waiting['no_successor']:
                return waiting_status(waiting)
            record.status = AccountDeletion.EXECUTING
            record.save(update_fields=['status'])
    with transaction.atomic():
        record = AccountDeletion.objects.select_for_update().filter(
            pk=record_id, status=AccountDeletion.EXECUTING).first()
        if record is None:
            return 'skipped'
        user = get_user_model().objects.select_for_update().get(pk=record.user_id)
        identity = Identity.objects.filter(user=user, role='participant').first()
        if identity is not None and identity.roster_user_id:
            try:
                G.remove_account(rt.registration, identity.roster_user_id, eliminated=eliminated_teams(rt))
            except G.StillNeeded as exc:
                # The roster changed after the check and nothing was removed: wait again.
                record.status = AccountDeletion.PENDING
                record.save(update_fields=['status'])
                return waiting_status(exc.blockers)
            N.forget_recipient(rt.notifications, identity.roster_user_id)
        anonymise(user)
        finish(record, AccountDeletion.EXECUTED)
        audit(user.pk, 'account_deleted', actor='system')
    return 'executed'


def anonymise(user):
    """The row stays for the records that point at it; nothing on it identifies a person or signs in."""
    Identity.objects.filter(user=user).delete()
    AccountVerification.objects.filter(user=user).delete()
    Receipt.objects.filter(user=user).delete()
    user.username = f'deleted-account-{user.pk}'
    user.email = user.first_name = user.last_name = ''
    user.is_active, user.last_login = False, None
    user.set_unusable_password()
    user.save()
