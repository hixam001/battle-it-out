# SPDX-License-Identifier: AGPL-3.0-only
"""Password change and reset (BIO-405 / BIO-508, DEC-13; CN-169, CN-172, CN-219).

Any signed-in account changes its own password by giving the current one. Reset by an emailed single-use link is
for participant accounts linked to the official roster. Admin and Organizer recovery stays with the operator
(CN-154 item 11). A request is answered the same way for every address. The link proves control of the official
email, so for a claim still awaiting verification it also verifies it, replacing a password nobody has proved.
"""
from django.conf import settings
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import ValidationError as InvalidPassword
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_http_methods
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import ValidationError

from backend.registration import registration as G
from . import accounts, attempts
from . import domain as D
from .json_input import SafeJSONParser
from .models import AccountVerification, AuditEvent, Identity
from .views import body_fields, private

TOKEN_MAX_AGE = 60 * 60
TOKEN_SALT = 'bio.reset-password'
INVALID = 'This reset link is not valid.'


def pending_verification(user):
    return AccountVerification.objects.filter(user=user, verified_at=None).exists()


def recoverable(user):
    """True for a roster-linked participant who is active, or still waiting to verify the email."""
    identity = Identity.objects.filter(user=user, role='participant').first()
    return bool(identity and identity.roster_user_id and user.email and not user.is_superuser
                and not user.is_staff and (user.is_active or pending_verification(user)))


def account_for(email):
    User = get_user_model()
    found = list(User.objects.filter(Q(username__iexact=email) | Q(email__iexact=email))[:2])
    return found[0] if len(found) == 1 and recoverable(found[0]) else None


def reset_token(user):
    return signing.dumps({'u': user.pk, 'p': accounts.password_stamp(user)}, salt=TOKEN_SALT)


@sensitive_variables()
@api_view(['POST'])
@parser_classes([SafeJSONParser])
def change_password(request):
    """Replace the signed-in account's password. Other sessions and unused account links stop working."""
    fields = ('current_password', 'new_password')
    body = body_fields(request, fields, fields)
    current, new = body['current_password'], body['new_password']
    if not all(isinstance(value, str) and 0 < len(value) <= accounts.MAX_FIELD for value in (current, new)):
        raise ValidationError('Enter the current password and a new one.')
    keys = attempts.keys(request, request.user.get_username())
    with transaction.atomic():
        attempts.lock(keys)
        if attempts.limited(keys):
            return private({'error': {'message': 'Too many attempts. Try again later.'}}, 429)
        user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if not user.check_password(current):
            attempts.failed(keys)
            return private({'error': {'message': 'The current password is not right.'}}, 400)
        if new == current:
            raise ValidationError('Choose a password that differs from the current one.')
        try:
            validate_password(new, user=user)
        except InvalidPassword as exc:
            raise ValidationError(' '.join(exc.messages))
        user.set_password(new)
        user.save(update_fields=['password'])
        attempts.forget(user.get_username())
        AuditEvent.objects.create(actor_id_text=str(user.pk), tournament_id='', action='password_changed',
                                  detail={'user_id': str(user.pk)})
    update_session_auth_hash(request._request, user)  # this browser stays signed in
    return private({'status': 'changed', 'csrf': get_token(request._request)})


@csrf_protect
@require_http_methods(['POST'])
def request_reset(request):
    return accounts.request_account_link(request, purpose='reset', account_for=account_for,
                                         token_for=reset_token, sender=settings.BIO_PASSWORD_RESET_SENDER,
                                         expires_in=TOKEN_MAX_AGE, unavailable='Password reset is temporarily unavailable.')


@sensitive_variables()
@csrf_protect
@require_http_methods(['POST'])
def confirm_reset(request):
    body, error = accounts.body_of(request, {'token': accounts.MAX_TOKEN, 'password': accounts.MAX_FIELD})
    if error:
        return error
    try:
        data = signing.loads(body['token'], salt=TOKEN_SALT, max_age=TOKEN_MAX_AGE)
    except signing.SignatureExpired:
        return accounts.refusal(410, 'This reset link has expired. Request a new one.')
    except signing.BadSignature:
        return accounts.refusal(400, INVALID)
    try:
        return _reset(data, body['password'])
    except accounts.UNAVAILABLE:
        return accounts.refusal(503, 'Password reset is temporarily unavailable.')


@sensitive_variables()
def _reset(data, password):
    with transaction.atomic():
        user = get_user_model().objects.select_for_update().filter(pk=data['u']).first()
        # A used link no longer matches the stored password.
        if user is None or not recoverable(user) \
                or not constant_time_compare(data['p'], accounts.password_stamp(user)):
            return accounts.refusal(400, INVALID)
        try:
            validate_password(password, user=user)
        except InvalidPassword as exc:
            return accounts.refusal(400, ' '.join(exc.messages))
        verifying = pending_verification(user)
        if verifying:
            registration = D.runtime().registration
            identity = Identity.objects.get(user=user)
            confirmed = 0
            for member in G.memberships(registration, identity.roster_user_id):
                try:
                    G.confirm_email(registration, member['tournament_id'], identity.roster_user_id)
                except (G.Closed, G.NotFound):
                    continue
                confirmed += 1
            if not confirmed:
                return accounts.refusal(410, 'Registration closed before the email was verified.')
            user.is_active = True
            AccountVerification.objects.filter(user=user).update(verified_at=timezone.now())
        user.set_password(password)  # also ends every signed-in session of this account
        user.save(update_fields=['password', 'is_active'])
        attempts.forget(user.get_username())
        AuditEvent.objects.create(actor_id_text=str(user.pk), tournament_id='', action='password_reset',
                                  detail={'user_id': str(user.pk), 'verified_email': verifying})
    return JsonResponse({'status': 'reset', 'verified_email': verifying})
