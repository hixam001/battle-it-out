# SPDX-License-Identifier: AGPL-3.0-only
"""PostgreSQL limits for sign-in, account email requests, uploads and disputes. Only digests are stored."""
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.db import connection
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import LoginAttempt
from .network import source as client_source

WINDOW = timedelta(minutes=15)
LIMIT = 10
LINK_PER_ADDRESS = 3
LINK_PER_SOURCE = 10
UPLOADS_PER_TEAM = 20          # interim: each accepted upload costs a trial match on the worker
DISPUTE_ACTIONS_PER_USER = 20  # interim: each one is stored for staff to read


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def account_key(account):
    # Sign-in accepts an email with surrounding space and any case, so all of those are one account here.
    return digest('account\0' + account.strip().casefold())


def keys(request, account):
    return sorted((digest('source\0' + client_source(request)), account_key(account)))


DEVICE_COOKIE = 'bio_device'
DEVICE_SALT = 'bio.known-device'
DEVICE_MAX_AGE = 180 * 24 * 60 * 60


def remember_device(response, user):
    """Mark a browser that has just proved this account's password."""
    value = signing.dumps({'u': user.pk, 'p': _password_mark(user), 'n': secrets.token_hex(16)}, salt=DEVICE_SALT)
    response.set_cookie(DEVICE_COOKIE, value, max_age=DEVICE_MAX_AGE, httponly=True, samesite='Lax',
                        secure=settings.SESSION_COOKIE_SECURE, path='/api/v1/auth/')


def _password_mark(user):
    return salted_hmac(DEVICE_SALT, user.password, algorithm='sha256').hexdigest()[:32]


def sign_in_keys(request, account, user):
    """A known browser is limited on its own, so neither somebody guessing at the same account nor a shared
    campus address can lock its owner out (SEC-011). Everybody else shares the account and source limits."""
    value = request.COOKIES.get(DEVICE_COOKIE)
    if value and user is not None:
        try:
            data = signing.loads(value, salt=DEVICE_SALT, max_age=DEVICE_MAX_AGE)
            if data['u'] == user.pk and constant_time_compare(data['p'], _password_mark(user)):
                return [digest('device\0' + data['n'])]
        except (signing.BadSignature, KeyError, TypeError):
            pass
    return keys(request, account)


def code_key(user):
    """Authenticator codes have one limit per account, whatever browser or address they come from: the limits
    of `sign_in_keys` are separate for every known browser, and each sign-in makes another one (SEC-028)."""
    return digest(f'second-factor\0{user.pk}')


def lock(items):
    """Serialize the limit check and the failure count, in stable order, until the transaction ends."""
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            for key in items:
                cursor.execute('SELECT pg_advisory_xact_lock(%s)', [int(key[:15], 16)])


def count(key):
    """Attempts recorded under one key within the window; older rows are removed."""
    since = timezone.now() - WINDOW
    LoginAttempt.objects.filter(at__lt=since).delete()
    return LoginAttempt.objects.filter(key=key, at__gte=since).count()


def limited(items):
    return any(count(key) >= LIMIT for key in items)


def failed(items):
    LoginAttempt.objects.bulk_create([LoginAttempt(key=key) for key in items])


def record_link_request(request, email, purpose):
    """Check and count a link request inside the caller's transaction, before account lookup."""
    source = digest(purpose + '-source\0' + client_source(request))
    address = digest(purpose + '-address\0' + email)
    items = sorted((source, address))
    lock(items)
    if count(source) >= LINK_PER_SOURCE or count(address) >= LINK_PER_ADDRESS:
        return False
    failed(items)
    return True


def record_action(kind, who, limit):
    """Count one costly action inside the caller's transaction; False when `who` is over the limit."""
    key = digest(kind + '\0' + who)
    lock([key])
    if count(key) >= limit:
        return False
    failed([key])
    return True


def forget(account):
    """Clear the failures counted against one account, once its owner has proved who they are."""
    LoginAttempt.objects.filter(key=account_key(account)).delete()
