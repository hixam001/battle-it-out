# SPDX-License-Identifier: AGPL-3.0-only
"""Scoped Organizer assignments with versioned, audited Admin writes."""
import re

from django.contrib.auth import get_user_model
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser

from backend.tournaments import tournaments as T
from . import assignment_store as A, domain as D
from .audit import _number
from .models import Identity, OrganizerAssignment, TournamentAccess
from .tournament_lifecycle import StateConflict, revision
from .views import body_fields, mutate, private, text


def assignment_view(record):
    return {
        'id': str(record.pk), 'tournament_id': record.tournament_id,
        'organizer_user_id': str(record.user_id), 'assigned_by': record.assigned_by,
        'assigned_at': record.created_at.isoformat(), 'revoked_by': record.revoked_by, 'active': record.active,
        'revoked_at': record.revoked_at.isoformat() if record.revoked_at else None,
    }


def require_admin(user):
    if not user.is_active or not user.is_superuser:
        raise PermissionDenied('Admin access is required.')


def authorize(user, tid):
    require_admin(user)
    tournament = D.runtime().tournaments.store.snapshot()['tournaments'].get(tid)
    if tournament is None:
        raise NotFound()
    if tournament['status'] == T.DELETED:
        raise StateConflict('The tournament has been deleted.')


def list_assignments(request, tid):
    who, _ = D.tournament(request.user, tid, staff=True)
    query = request.query_params
    if set(query) - {'limit', 'offset', 'include_revoked'} or any(len(query.getlist(key)) != 1 for key in query):
        raise ValidationError('Unsupported or repeated assignment query parameters.')
    history = query.get('include_revoked', 'false')
    if history not in ('true', 'false'):
        raise ValidationError('include_revoked must be true or false.')
    if history == 'true' and who.role != 'admin':
        raise PermissionDenied('Admin access is required to read assignment history.')
    limit = _number(query, 'limit', 50, 1, 200)
    offset = _number(query, 'offset', 0, 0, 2_147_483_647)
    version = TournamentAccess.objects.filter(pk=tid).values_list('version', flat=True).first() or 1
    records = OrganizerAssignment.objects.filter(tournament_id=tid)
    if history == 'false':
        records = records.filter(active=True, user__is_active=True, user__is_superuser=False,
                                 user__identity__role='organizer')
    items = list(records.order_by('pk')[offset:offset + limit + 1])
    return private({'items': [assignment_view(record) for record in items[:limit]], 'access_version': version,
                    'next_offset': offset + limit if len(items) > limit else None})


@api_view(['GET'])
def organizers(request):
    """Accounts an Admin may assign: active, provisioned Organizers. Not the proposed user directory (CN-026)."""
    require_admin(request.user)
    query = request.query_params
    if set(query) - {'limit', 'offset'} or any(len(query.getlist(key)) != 1 for key in query):
        raise ValidationError('Unsupported or repeated Organizer query parameters.')
    limit = _number(query, 'limit', 50, 1, 200)
    offset = _number(query, 'offset', 0, 0, 2_147_483_647)
    accounts = get_user_model().objects.filter(is_active=True, is_superuser=False, identity__role='organizer')
    items = list(accounts.order_by('username', 'pk')[offset:offset + limit + 1])
    return private({'items': [{'id': str(user.pk), 'username': user.username} for user in items[:limit]],
                    'next_offset': offset + limit if len(items) > limit else None})


def record_id(value):
    if not isinstance(value, str) or not re.fullmatch(r'[1-9][0-9]{0,18}', value) or int(value) > 2**63 - 1:
        return None
    return int(value)


def confirmed_change(request, *extra_fields):
    fields = ('confirm', 'expected_version', 'reason', *extra_fields)
    body = body_fields(request, fields, fields)
    if body['confirm'] is not True:
        raise ValidationError('Confirm the Organizer assignment change.')
    reason = text(body, 'reason', 500)
    if re.search(r'[\ud800-\udfff]', reason):
        raise ValidationError('Enter a valid reason.')
    return body, revision(body), reason


def change_result(record, version, audit):
    return {'assignment': assignment_view(record), 'access_version': version.version,
            'audit_event_id': str(audit.pk) if audit else None}


def locked_revision(tid, expected_version):
    try:
        return A.lock_revision(tid, expected_version)
    except A.RevisionConflict as exc:
        raise StateConflict(str(exc)) from exc


@api_view(['GET', 'POST'])
@parser_classes([JSONParser])
def assignments(request, tid):
    if request.method == 'GET':
        return list_assignments(request, tid)
    require_admin(request.user)
    body, expected, reason = confirmed_change(request, 'organizer_user_id')
    target = record_id(body['organizer_user_id'])
    if target is None:
        raise ValidationError('organizer_user_id must be a valid account ID.')

    def action():
        accounts = get_user_model().objects.filter(pk=target)
        if not accounts.exists():
            raise NotFound('No such account.')
        user = accounts.select_for_update().filter(is_active=True, is_superuser=False).first()
        if user is None or not Identity.objects.filter(user=user, role='organizer').exists():
            raise StateConflict('Select an active account provisioned as an Organizer.')
        version = locked_revision(tid, expected)
        record, event = A.assign(version, user, str(request.user.pk), reason)
        return change_result(record, version, event), 201 if event else 200

    return mutate(request, tid, action, authorize=lambda user: authorize(user, tid))


@api_view(['DELETE'])
@parser_classes([JSONParser])
def assignment(request, tid, aid):
    require_admin(request.user)
    _, expected, reason = confirmed_change(request)
    scope = OrganizerAssignment.objects.filter(tournament_id=tid, pk=record_id(aid))

    def action():
        record = scope.first()
        if record is None:
            raise NotFound()
        if record.active:
            get_user_model().objects.select_for_update().get(pk=record.user_id)
            record.refresh_from_db()
        version = locked_revision(tid, expected)
        event = A.revoke(version, record, str(request.user.pk), reason)
        return change_result(record, version, event), 200

    return mutate(request, tid, action, authorize=lambda user: authorize(user, tid))
