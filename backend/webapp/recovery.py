# SPDX-License-Identifier: AGPL-3.0-only
"""Password reset by an emailed single-use link (BIO-508, DEC-13; CN-169, CN-172).

For participant accounts linked to the official roster. Admin and Organizer recovery stays with the operator
(CN-154 item 11). A request is answered the same way for every address. The link proves control of the official
email, so for a claim still awaiting verification it also verifies it, replacing a password nobody has proved.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import ValidationError as InvalidPassword
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_http_methods

from backend.registration import registration as G
from . import accounts, attempts
from . import domain as D
from .delivery import hand_over
from .models import AccountVerification, AuditEvent, Identity

TOKEN_MAX_AGE = 60 * 60
TOKEN_SALT = 'bio.reset-password'
# Requests in one limiter window.
PER_ADDRESS = 3
PER_SOURCE = 10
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
@csrf_protect
@require_http_methods(['POST'])
def request_reset(request):
    body, error = accounts.body_of(request, {'email': G.MAX_EMAIL})
    if error:
        return error
    try:
        email = G.normalize_email(body['email'])
    except G.Invalid:
        return accounts.refusal(400, 'Enter a valid email address.')
    source = attempts.digest('reset-source\0' + request.META.get('REMOTE_ADDR', ''))
    address = attempts.digest('reset-address\0' + email)
    keys = sorted((source, address))
    try:
        with transaction.atomic():
            attempts.lock(keys)
            # Counted before anybody looks for an account, so the limit says nothing about one.
            if attempts.count(source) >= PER_SOURCE or attempts.count(address) >= PER_ADDRESS:
                return accounts.refusal(429, 'Too many attempts. Try again later.')
            attempts.failed(keys)
            user = account_for(email)
            message = (user.email, reset_token(user)) if user else None
    except accounts.UNAVAILABLE:
        return accounts.refusal(503, 'Password reset is temporarily unavailable.')
    sender = settings.BIO_PASSWORD_RESET_SENDER
    if message and sender:  # a failed handoff is logged and answered like any other request
        hand_over(sender, email=message[0], token=message[1], expires_in=TOKEN_MAX_AGE)
    return JsonResponse({'status': 'requested', 'delivery': 'queued' if sender else 'unavailable'}, status=202)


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
