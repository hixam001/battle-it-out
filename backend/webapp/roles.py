# SPDX-License-Identifier: AGPL-3.0-only
"""Admin user directory, platform role replacement and suspension (BIO-406, CN-026, CN-154, CN-220).

An account holds exactly one role. ADMIN is the Django superuser flag; ORGANIZER and PARTICIPANT are the
identity record. Creating and recovering Admin or staff accounts stays an operator task. A role never changes the
roster: participant authority still comes only from a verified membership.

Suspension stops an account signing in and deletes its sessions, and nothing else: its role, assignments, roster entry
and history stay, so reactivation restores what it had.
"""
from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.sessions.models import Session
from django.db import connection, transaction
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import NotFound, ValidationError

from .json_input import SafeJSONParser
from . import assignment_store as A
from .assignments import record_id, require_admin
from .paging import number
from .models import AccountDeletion, AccountVerification, AuditEvent, Identity, OrganizerAssignment, UserAccess
from .tournament_lifecycle import StateConflict, revision
from .views import body_fields, mutate, private, text

ROLES = ('ADMIN', 'ORGANIZER', 'PARTICIPANT')
# One transaction-scoped lock orders every role change, so two changes cannot each keep "the other" Admin.
ROLE_LOCK = 0x62696f726f6c65


def role_of(user, identity):
    if user.is_superuser:
        return 'ADMIN'
    return 'ORGANIZER' if identity is not None and identity.role == 'organizer' else 'PARTICIPANT'


def summaries(users):
    """The documented account fields only: no password state, tokens, memberships or files."""
    ids = [user.pk for user in users]
    identities = {row.user_id: row for row in Identity.objects.filter(user_id__in=ids)}
    verifications = {row.user_id: row for row in AccountVerification.objects.filter(user_id__in=ids)}
    versions = dict(UserAccess.objects.filter(user_id__in=ids).values_list('user_id', 'version'))
    deleted = set(AccountDeletion.objects.filter(user_id__in=ids, status=AccountDeletion.EXECUTED)
                  .values_list('user_id', flat=True))
    result = []
    for user in users:
        verification = verifications.get(user.pk)
        if user.pk in deleted:
            status = 'deleted'
        elif verification is not None and verification.verified_at is None:
            status = 'pending_verification'
        else:
            status = 'active' if user.is_active else 'suspended'
        verified_at = verification.verified_at if verification else None
        result.append({
            'id': str(user.pk), 'username': user.username, 'email': user.email or None, 'status': status,
            'email_verified_at': verified_at.isoformat() if verified_at else None,
            'roles': [] if status == 'deleted' else [role_of(user, identities.get(user.pk))],
            'access_version': versions.get(user.pk, 1),
        })
    return result


def find(value):
    user = get_user_model().objects.filter(pk=record_id(value)).first()
    if user is None:
        raise NotFound('No such account.')
    return user


@api_view(['GET'])
def users(request):
    require_admin(request.user)
    query = request.query_params
    if set(query) - {'limit', 'offset'} or any(len(query.getlist(key)) != 1 for key in query):
        raise ValidationError('Unsupported or repeated account query parameters.')
    limit = number(query, 'limit', 50, 1, 200)
    offset = number(query, 'offset', 0, 0, 2_147_483_647)
    found = list(get_user_model().objects.order_by('pk')[offset:offset + limit + 1])
    return private({'items': summaries(found[:limit]),
                    'next_offset': offset + limit if len(found) > limit else None})


@api_view(['GET'])
def user_detail(request, user_id):
    require_admin(request.user)
    return private(summaries([find(user_id)])[0])


@api_view(['GET'])
def roles(request):
    require_admin(request.user)
    return private({'roles': list(ROLES)})


@api_view(['PUT'])
@parser_classes([SafeJSONParser])
def user_roles(request, user_id):
    require_admin(request.user)
    fields = ('roles', 'expected_version', 'reason', 'confirm')
    body = body_fields(request, fields, fields)
    if body['confirm'] is not True:
        raise ValidationError('Confirm the role change.')
    wanted = body['roles']
    if not isinstance(wanted, list) or len(wanted) != 1 or wanted[0] not in ROLES:
        raise ValidationError('roles must name exactly one of: ' + ', '.join(ROLES) + '.')
    expected, reason = revision(body), text(body, 'reason', 500)

    def action():
        return replace_role(request.user, user_id, wanted[0], expected, reason)

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s)', [ROLE_LOCK])
        return mutate(request, None, action, authorize=require_admin)


@api_view(['PUT'])
@parser_classes([SafeJSONParser])
def user_status(request, user_id):
    require_admin(request.user)
    fields = ('status', 'expected_version', 'reason', 'confirm')
    body = body_fields(request, fields, fields)
    if body['confirm'] is not True:
        raise ValidationError('Confirm the account status change.')
    wanted = body['status']
    if wanted not in ('active', 'suspended'):
        raise ValidationError('status must be active or suspended.')
    expected, reason = revision(body), text(body, 'reason', 500)

    def action():
        return replace_status(request.user, user_id, wanted, expected, reason)

    # The role lock too: suspending and demoting must not each leave "the other" Admin.
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s)', [ROLE_LOCK])
        return mutate(request, None, action, authorize=require_admin)


def replace_status(admin, user_id, wanted, expected, reason):
    """Runs inside the role lock and the request transaction."""
    User = get_user_model()
    target = User.objects.select_for_update().get(pk=find(user_id).pk)
    access, _ = UserAccess.objects.select_for_update().get_or_create(user=target)
    if access.version != expected:
        raise StateConflict('This account\'s access changed. Reload before editing.')
    if AccountVerification.objects.filter(user=target, verified_at=None).exists():
        raise StateConflict('This account has not verified its email.')
    if AccountDeletion.objects.filter(user=target).exclude(status=AccountDeletion.CANCELLED).exists():
        raise StateConflict('This account is deleted or has an unfinished deletion request.')
    current = 'active' if target.is_active else 'suspended'
    result = {'user_id': str(target.pk), 'status': wanted, 'access_version': access.version, 'audit_event_id': None}
    if wanted == current:
        return result, 200
    if wanted == 'suspended':
        if target.pk == admin.pk:
            raise StateConflict('You cannot suspend your own account.')
        if target.is_superuser and not User.objects.filter(
                is_superuser=True, is_active=True).exclude(pk=target.pk).exists():
            raise StateConflict('The last active Admin cannot be suspended.')
    target.is_active = wanted == 'active'
    target.save(update_fields=['is_active'])
    if wanted == 'suspended':
        end_sessions(target)
    access.version += 1
    access.save(update_fields=['version'])
    event = AuditEvent.objects.create(
        actor_id_text=str(admin.pk), tournament_id='',
        action='account_suspended' if wanted == 'suspended' else 'account_reactivated',
        detail={'user_id': str(target.pk), 'version': access.version, 'reason': reason})
    result.update(access_version=access.version, audit_event_id=str(event.pk))
    return result, 200


def end_sessions(user):
    """Delete the stored sessions. An inactive user is only ignored, so an old cookie would work again later."""
    ended = [session.pk for session in Session.objects.iterator()
             if session.get_decoded().get(SESSION_KEY) == str(user.pk)]
    Session.objects.filter(pk__in=ended).delete()


def replace_role(admin, user_id, role, expected, reason):
    """Runs inside the role lock and the request transaction."""
    User = get_user_model()
    target = find(user_id)
    target = User.objects.select_for_update().get(pk=target.pk)
    access, _ = UserAccess.objects.select_for_update().get_or_create(user=target)
    if access.version != expected:
        raise StateConflict('This account\'s access changed. Reload before editing.')
    identity = Identity.objects.filter(user=target).first()
    current = role_of(target, identity)
    verification = AccountVerification.objects.filter(user=target).first()
    if not target.is_active or (verification is not None and verification.verified_at is None):
        raise StateConflict('Only an active, verified account can hold a role.')
    if AccountDeletion.objects.filter(user=target).exclude(status=AccountDeletion.CANCELLED).exists():
        raise StateConflict('This account is deleted or has an unfinished deletion request.')
    result = {'user_id': str(target.pk), 'roles': [role], 'access_version': access.version, 'audit_event_id': None}
    if role == current:
        return result, 200
    if current == 'ADMIN' and not User.objects.filter(is_superuser=True, is_active=True).exclude(pk=target.pk).exists():
        raise StateConflict('The last active Admin cannot lose that role.')

    target.is_superuser = role == 'ADMIN'
    target.save(update_fields=['is_superuser'])
    if role != 'ADMIN':
        # The roster link survives: the roster, not the role, decides participant membership.
        Identity.objects.update_or_create(user=target, defaults={'role': role.lower()})
    revoked = []
    if current == 'ORGANIZER':
        for assignment in OrganizerAssignment.objects.filter(user=target, active=True).order_by('tournament_id'):
            A.revoke(A.lock_revision(assignment.tournament_id), assignment, str(admin.pk), reason)
            revoked.append(assignment.tournament_id)
    access.version += 1
    access.save(update_fields=['version'])
    event = AuditEvent.objects.create(
        actor_id_text=str(admin.pk), tournament_id='', action='account_role_changed',
        detail={'user_id': str(target.pk), 'from': current, 'to': role, 'version': access.version,
                'revoked_assignments': len(revoked), 'reason': reason})
    result.update(access_version=access.version, audit_event_id=str(event.pk))
    return result, 200
