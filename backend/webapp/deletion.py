# SPDX-License-Identifier: AGPL-3.0-only
"""Participant account deletion: request, cancel and execution (BIO-608, SRD-065..067, FLOW-07).

A request waits while the participant's team is competing. `process_account_deletions` executes eligible
requests: roster entries and the personal inbox are removed, captaincy passes to the next member or the team is
left without one (DEC-07), and the account is anonymised. Results, brackets and audit records keep only
pseudonymous identifiers.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import PermissionDenied, ValidationError

from backend.notifications import notifications as N
from backend.registration import registration as G
from backend.tournaments import tournaments as T
from .accounts import TOKEN_MAX_AGE
from .json_input import SafeJSONParser
from . import attempts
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
    return 'queued' if waiting['competing'] else 'scheduled'


def operations_summary(rt):
    """Unfinished requests for the Admin, counted by what each is waiting for."""
    records = list(AccountDeletion.objects.filter(status__in=UNFINISHED).select_related('user')
                   .order_by('requested_at', 'pk')[:OPERATIONS_LIMIT + 1])
    counts = {'scheduled': 0, 'queued': 0, 'executing': 0}
    eliminated = eliminated_teams(rt) if records else None
    for record in records[:OPERATIONS_LIMIT]:
        if record.status == AccountDeletion.EXECUTING:
            counts['executing'] += 1
            continue
        counts[waiting_status(blockers(rt, record.user, eliminated))] += 1
    return {**counts, 'truncated': len(records) > OPERATIONS_LIMIT}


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
            'teams_left_without_captain': waiting['no_successor']}


@sensitive_variables()
def _check_deletion_request(request):
    """Asking for deletion needs the password again: a borrowed or stolen session is not enough (SEC-014)."""
    fields = ('confirm', 'password')
    body = body_fields(request, fields, fields)
    password = body['password']
    if body['confirm'] is not True:
        raise ValidationError('Confirm the deletion request.')
    if not isinstance(password, str) or not 0 < len(password) <= 256:
        raise ValidationError('Enter your password.')
    keys = attempts.keys(request, request.user.get_username())
    with transaction.atomic():
        attempts.lock(keys)
        if attempts.limited(keys):
            return private({'error': {'message': 'Too many attempts. Try again later.'}}, 429)
        if not get_user_model().objects.get(pk=request.user.pk).check_password(password):
            attempts.failed(keys)
            return private({'error': {'message': 'The password is not right.'}}, 400)
    return None


@api_view(['GET', 'POST', 'DELETE'])
@parser_classes([SafeJSONParser])
def request_view(request):
    require_participant(request.user)
    if request.method == 'GET':
        return private(view_of(AccountDeletion.objects.filter(user=request.user, status__in=UNFINISHED).first()))
    if request.method == 'POST':
        refused = _check_deletion_request(request)
        if refused:
            return refused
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
    """Carry out one request if nothing blocks it. Returns `executed`, `queued` or `skipped`.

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
            if waiting['competing']:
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


def pending_accounts():
    """Unverified participant accounts whose last verification link has expired."""
    cutoff = timezone.now() - timedelta(seconds=TOKEN_MAX_AGE)
    return AccountVerification.objects.filter(
        verified_at=None, requested_at__lt=cutoff, user__is_active=False, user__is_staff=False,
        user__is_superuser=False, user__identity__role='participant')


def can_still_verify(rt, user_id):
    """A claim can be confirmed only while its tournament is not yet running; none ever goes back to that."""
    places = G.memberships(rt.registration, user_id)
    tournaments = rt.registration.tournaments.store.snapshot()['tournaments']
    finished = (T.RUNNING, T.COMPLETED, T.ARCHIVED, T.DELETED, None)
    return any(tournaments.get(m['tournament_id'], {}).get('status') not in finished for m in places)


def expire_pending_account(user_pk, *, dry_run=False):
    """Anonymise one abandoned sign-up. Returns `expired` or `kept`. The official roster is not changed."""
    rt = D.runtime()
    with transaction.atomic():
        # The same row lock registration and verification take, so neither can finish in between.
        user = get_user_model().objects.select_for_update().get(pk=user_pk)
        if not pending_accounts().filter(user=user).exists():
            return 'kept'
        identity = Identity.objects.get(user=user)
        if identity.roster_user_id and can_still_verify(rt, identity.roster_user_id):
            return 'kept'
        if not dry_run:
            anonymise(user)
            audit(user.pk, 'pending_account_expired', actor='system')
    return 'expired'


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
