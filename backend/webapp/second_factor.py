# SPDX-License-Identifier: AGPL-3.0-only
"""Authenticator-app codes for Admin and Organizer accounts (SEC-012, CN-230).

Codes are RFC 6238 (SHA-1, 6 digits, 30 seconds), which every authenticator app reads. Each code works once.
Ten backup codes cover a lost phone; the operator command `reset_second_factor` covers losing those too.

A signed-in session counts as checked only while it carries a stamp of the account's current secret, so replacing
or resetting the secret ends the check in every other session. Participants are not affected.
"""
import base64
import hashlib
import hmac
import secrets
import struct
import time

from django.conf import settings
from django.db import OperationalError as DjangoOperationalError
from django.http import JsonResponse
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_variables
from psycopg import OperationalError as PostgresOperationalError

from .models import AuditEvent, Identity, SecondFactor

STEP, DIGITS, DRIFT_STEPS = 30, 6, 1
BACKUP_CODES = 10
BACKUP_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
SESSION_KEY = 'bio_second_factor'
# What a signed-in staff session may still reach before its code is checked.
OPEN_PATHS = ('/api/v1/auth/', '/api/v1/me/second-factor/', '/api/v1/health/', '/api/v1/ready/')
REQUIRED_MESSAGE = 'Set up or enter your authenticator code to continue.'


def code_at(secret, step):
    mac = hmac.new(base64.b32decode(secret), struct.pack('>Q', step), hashlib.sha1).digest()
    offset = mac[-1] & 0x0F
    value = struct.unpack('>I', mac[offset:offset + 4])[0] & 0x7FFFFFFF
    return f'{value % 10 ** DIGITS:0{DIGITS}d}'


def matching_step(secret, code, after, now=None):
    """The time step `code` belongs to, if it is current and newer than the last one used."""
    if len(code) != DIGITS or not (code.isascii() and code.isdigit()):
        return None
    current = int((time.time() if now is None else now) // STEP)
    for step in range(current - DRIFT_STEPS, current + DRIFT_STEPS + 1):
        if step > after and hmac.compare_digest(code_at(secret, step), code):
            return step
    return None


def new_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode()


def _backup_key(code):
    return ''.join(c for c in code.upper() if c.isalnum())


def backup_digest(code):
    return hashlib.sha256(_backup_key(code).encode()).hexdigest()


def is_staff_account(user):
    return bool(user.is_superuser or user.is_staff
                or Identity.objects.filter(user=user, role='organizer').exists())


def enrolled(user):
    return SecondFactor.objects.filter(user=user, confirmed_at__isnull=False).first()


def stamp(factor):
    return salted_hmac('bio.second-factor', factor.secret, algorithm='sha256').hexdigest()[:32]


def pending(request):
    """What a signed-in session still has to do: `setup`, `verify` or None."""
    user = request.user
    if not user.is_authenticated or not is_staff_account(user):
        return None
    factor = enrolled(user)
    if factor is None:
        return 'setup' if settings.BIO_STAFF_SECOND_FACTOR else None
    return None if request.session.get(SESSION_KEY) == stamp(factor) else 'verify'


def mark_checked(request, factor):
    request.session[SESSION_KEY] = stamp(factor)


@sensitive_variables()
def spend(user, code):
    """Accept an app code or a backup code, once. Call inside a transaction."""
    factor = SecondFactor.objects.select_for_update().filter(user=user, confirmed_at__isnull=False).first()
    if factor is None:
        return None
    step = matching_step(factor.secret, code.replace(' ', ''), factor.last_step)
    if step is not None:
        factor.last_step = step
        factor.save(update_fields=['last_step'])
        return factor
    digest = backup_digest(code)
    if digest in factor.backup_digests:
        factor.backup_digests = [d for d in factor.backup_digests if d != digest]
        factor.save(update_fields=['backup_digests'])
        audit(user, 'second_factor_backup_code_used', remaining=len(factor.backup_digests))
        return factor
    return None


def audit(user, action, **detail):
    AuditEvent.objects.create(actor_id_text=str(user.pk), tournament_id='', action=action,
                              detail={'user_id': str(user.pk), **detail})


class SecondFactorMiddleware:
    """A staff session that has not given its code reaches nothing but sign-in and set-up."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info
        if path.startswith('/api/') and not path.startswith(OPEN_PATHS):
            try:
                waiting = pending(request)
            except (DjangoOperationalError, PostgresOperationalError):
                return JsonResponse({'error': {}}, status=503)
            if waiting:
                return JsonResponse(
                    {'error': {'message': REQUIRED_MESSAGE, 'code': 'SECOND_FACTOR_REQUIRED'}}, status=403)
        return self.get_response(request)
