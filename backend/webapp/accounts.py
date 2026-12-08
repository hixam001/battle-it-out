# SPDX-License-Identifier: AGPL-3.0-only
"""Public participant registration and email verification (BIO-405 / BIO-502, SRD-039..044).

The official roster stays authoritative. A right email and invitation code claim the roster entry and create an
inactive account; the account works only after the token sent to that email comes back with the password chosen
at registration, so neither a stolen code nor a mistaken click activates somebody else's password.

The roster and the accounts live in different stores. The roster user id is derived from the email, so a request
that stopped after the claim is completed by sending it again.
"""
import json

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import ValidationError as InvalidPassword
from django.db import OperationalError as DjangoOperationalError, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_http_methods
from psycopg import OperationalError as PostgresOperationalError

from backend.match_orchestrator.store import StoreUnavailable
from backend.registration import registration as G
from .json_input import storable
from . import attempts
from . import domain as D
from .delivery import hand_over, later
from .network import source as client_source
from .models import AccountVerification, Identity

# The verification link lifetime is an interim default.
TOKEN_MAX_AGE = 48 * 60 * 60
TOKEN_SALT = 'bio.verify-email'
MAX_FIELD = 256
MAX_TOKEN = 512
UNAVAILABLE = (StoreUnavailable, DjangoOperationalError, PostgresOperationalError)


class AccountExists(G.RegistrationError):
    """The email already has an account that this request may not use."""


class TooManyPasswords(G.RegistrationError):
    pass


def refusal(status, message, *, code=None):
    error = {'message': message}
    if code:
        error['code'] = code
    return JsonResponse({'error': error}, status=status)


def body_of(request, fields):
    if request.content_type != 'application/json':
        return None, refusal(415, 'Send a JSON request.')
    try:
        body = json.loads(request.body)
        if not isinstance(body, dict) or set(body) != set(fields) or not all(
                isinstance(body[name], str) and 0 < len(body[name]) <= limit for name, limit in fields.items()) \
                or not storable(body):
            raise ValueError()
    except (ValueError, UnicodeError, RecursionError):
        return None, refusal(400, 'Send exactly these text fields: ' + ', '.join(fields) + '.')
    return body, None


def roster_user_id(email):
    return 'acct-' + salted_hmac('bio.roster-user', email, algorithm='sha256').hexdigest()[:32]


def password_stamp(user):
    return salted_hmac('bio.verify-password', user.password, algorithm='sha256').hexdigest()[:32]


def verification_token(user):
    return signing.dumps({'u': user.pk, 'p': password_stamp(user)}, salt=TOKEN_SALT)


def deliver(email, token):
    """Hand the token to the configured sender."""
    if not settings.BIO_VERIFICATION_SENDER:
        return 'unavailable'
    return hand_over(settings.BIO_VERIFICATION_SENDER, email=email, token=token, expires_in=TOKEN_MAX_AGE)


def pending_account_for(email):
    pending = AccountVerification.objects.filter(
        verified_at=None, user__email__iexact=email, user__is_active=False,
        user__is_staff=False, user__is_superuser=False, user__identity__role='participant',
        user__identity__roster_user_id__isnull=False,
    ).exclude(user__identity__roster_user_id='').select_related('user')
    found = list(pending[:2])
    return found[0].user if len(found) == 1 else None


@sensitive_variables()
def request_account_link(request, *, purpose, account_for, token_for, sender, expires_in, unavailable):
    body, error = body_of(request, {'email': G.MAX_EMAIL})
    if error:
        return error
    try:
        email = G.normalize_email(body['email'])
    except G.Invalid:
        return refusal(400, 'Enter a valid email address.')
    try:
        with transaction.atomic():
            if not attempts.record_link_request(request, email, purpose):
                return refusal(429, 'Too many attempts. Try again later.')
            user = account_for(email) if sender else None
            message = (user.email, token_for(user)) if user else None
    except UNAVAILABLE:
        return refusal(503, unavailable)
    if message:
        later(sender, email=message[0], token=message[1], expires_in=expires_in)
    return JsonResponse({'status': 'requested', 'delivery': 'queued' if sender else 'unavailable'}, status=202)


@csrf_protect
@require_http_methods(['POST'])
def resend_verification(request):
    return request_account_link(request, purpose='verify', account_for=pending_account_for,
                                token_for=verification_token, sender=settings.BIO_VERIFICATION_SENDER,
                                expires_in=TOKEN_MAX_AGE, unavailable='Verification is temporarily unavailable.')


@sensitive_variables()
@csrf_protect
@require_http_methods(['POST'])
def register(request):
    body, error = body_of(request, {'tournament_id': 128, 'email': G.MAX_EMAIL, 'invitation_code': 64,
                                    'password': MAX_FIELD})
    if error:
        return error
    User = get_user_model()
    try:
        email = G.normalize_email(body['email'])
    except G.Invalid:
        return refusal(400, 'Enter a valid email address.')
    if len(email) > User._meta.get_field(User.USERNAME_FIELD).max_length:
        return refusal(400, 'This email address is too long for an account. Contact your Organizer.')
    # Checked for every request, so the answer never depends on whether an account exists.
    try:
        validate_password(body['password'], user=User(username=email, email=email))
    except InvalidPassword as exc:
        return refusal(400, ' '.join(exc.messages))
    try:
        response, token = _register(request, body, email)
    except UNAVAILABLE:
        return refusal(503, 'Registration is temporarily unavailable.')
    if isinstance(response, JsonResponse):
        return response
    if token is not None:  # sent only after the account has committed
        response['verification_delivery'] = deliver(email, token)
    return JsonResponse(response, status=201)


def _register(request, body, email):
    """Claim and create under one account transaction. Returns (response, token still to be sent)."""
    User = get_user_model()
    password, tid = body['password'], body['tournament_id']
    keys = attempts.keys(request, email)
    with transaction.atomic():
        attempts.lock(keys)
        matches = list(User.objects.select_for_update().filter(
            Q(username__iexact=email) | Q(email__iexact=email))[:2])
        account = matches[0] if matches else None
        identity = Identity.objects.filter(user=account).first() if account else None
        verification = AccountVerification.objects.filter(user=account).first() if account else None
        user_id = identity.roster_user_id if identity and identity.roster_user_id else roster_user_id(email)

        def admit():
            if account is None:
                if Identity.objects.filter(roster_user_id=user_id).exists():
                    raise AccountExists()
                return
            pending = verification is not None and verification.verified_at is None
            if (len(matches) > 1 or account.is_superuser or account.is_staff
                    or (identity and identity.role != 'participant') or not (account.is_active or pending)
                    or (not (identity and identity.roster_user_id)
                        and Identity.objects.filter(roster_user_id=user_id).exists())):
                raise AccountExists()
            # A right code must not turn registration into an unlimited password check.
            if attempts.limited(keys):
                raise TooManyPasswords()
            if not account.check_password(password):
                attempts.failed(keys)
                raise AccountExists()

        try:
            membership = G.claim(D.runtime().registration, tid, email, body['invitation_code'], user_id,
                                 source=client_source(request), admit=admit)
        except G.Invalid:
            return refusal(400, 'Check the tournament ID and the registration fields.'), None
        except G.Mismatch:
            return refusal(422, 'The email and the invitation code do not match the roster.',
                           code='ROSTER_MISMATCH'), None
        except G.Closed:
            return refusal(410, 'Registration is not open for this tournament.'), None
        except G.RateLimited as exc:
            limited = refusal(429, 'Too many attempts. Try again later.')
            limited['Retry-After'] = str(int(exc.retry_after) + 1)
            return limited, None
        except TooManyPasswords:
            return refusal(429, 'Too many attempts. Try again later.'), None
        except AccountExists:
            return refusal(409, 'An account already uses this email. Enter its password, or ask your Organizer.'), None
        except G.Conflict as exc:
            return refusal(409, str(exc)), None

        # Operator-linked accounts have a roster identity and no verification row: the operator vouched for them.
        already = (verification is not None and verification.verified_at is not None) or (
            verification is None and bool(identity and identity.roster_user_id))
        # Staff send each code only to its own roster address, so the pair proves the address (CN-231).
        proven = settings.BIO_CODE_PROVES_EMAIL
        verified = already or proven
        if account is None:
            account = User.objects.create_user(email, email=email, password=password, is_active=proven)
        elif proven and not account.is_active:      # an unfinished sign-up; `admit` has checked its password
            account.is_active = True
            account.save(update_fields=['is_active'])
        if identity is None:
            Identity.objects.create(user=account, role='participant', roster_user_id=user_id)
        elif not identity.roster_user_id:
            identity.roster_user_id = user_id
            identity.save(update_fields=['roster_user_id'])
        token = None
        if verified:
            try:
                G.confirm_email(D.runtime().registration, membership['tournament_id'], user_id)
            except G.Closed:
                return refusal(410, 'Registration is not open for this tournament.'), None
            if not already:
                AccountVerification.objects.update_or_create(user=account, defaults={'verified_at': timezone.now()})
        else:
            AccountVerification.objects.update_or_create(user=account, defaults={})
            token = verification_token(account)
        return {
            'user_id': account.pk,
            'tournament_id': membership['tournament_id'],
            'team_id': membership['team_id'],
            'email_verification_required': not verified,
            'registration_status': 'active' if verified else 'pending_verification',
        }, token


@sensitive_variables()
@csrf_protect
@require_http_methods(['POST'])
def verify_email(request):
    body, error = body_of(request, {'token': MAX_TOKEN, 'password': MAX_FIELD})
    if error:
        return error
    try:
        data = signing.loads(body['token'], salt=TOKEN_SALT, max_age=TOKEN_MAX_AGE)
    except signing.SignatureExpired:
        return refusal(410, 'This verification link has expired. Request a new one.', code='VERIFICATION_EXPIRED')
    except signing.BadSignature:
        return refusal(400, 'This verification link is not valid.')
    try:
        return _verify(request, data, body['password'])
    except UNAVAILABLE:
        return refusal(503, 'Verification is temporarily unavailable.')


def _verify(request, data, password):
    User = get_user_model()
    username = User.objects.filter(pk=data['u']).values_list('username', flat=True).first()
    if username is None:
        return refusal(400, 'This verification link is not valid.')
    keys = attempts.keys(request, username)
    with transaction.atomic():
        attempts.lock(keys)
        user = User.objects.select_for_update().get(pk=data['u'])
        verification = AccountVerification.objects.filter(user=user).first()
        identity = Identity.objects.filter(user=user, role='participant').first()
        if verification is None or identity is None or not identity.roster_user_id \
                or not constant_time_compare(data['p'], password_stamp(user)):
            return refusal(400, 'This verification link is not valid.')
        if verification.verified_at is not None:
            return refusal(409, 'This email is already verified. Sign in.')
        if attempts.limited(keys):
            return refusal(429, 'Too many attempts. Try again later.')
        if not user.check_password(password):
            attempts.failed(keys)
            return refusal(400, 'Enter the password chosen at registration.')
        registration = D.runtime().registration
        confirmed = []
        for member in G.memberships(registration, identity.roster_user_id):
            try:
                G.confirm_email(registration, member['tournament_id'], identity.roster_user_id)
            except (G.Closed, G.NotFound):
                continue
            confirmed.append(member['tournament_id'])
        if not confirmed:
            return refusal(410, 'Registration closed before the email was verified.')
        user.is_active = True
        user.save(update_fields=['is_active'])
        verification.verified_at = timezone.now()
        verification.save(update_fields=['verified_at'])
    return JsonResponse({'status': 'verified', 'registration_status': 'active', 'tournament_ids': sorted(confirmed)})
