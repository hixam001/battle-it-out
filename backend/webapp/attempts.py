# SPDX-License-Identifier: AGPL-3.0-only
"""PostgreSQL limits for sign-in, account email requests, uploads and disputes. Only digests are stored."""
import hashlib
from datetime import timedelta

from django.db import connection
from django.utils import timezone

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


def record_action(kind, who, limit, retry_key=None):
    """Count one costly action inside the caller's transaction; False when `who` is over the limit.
    Repeating `retry_key` within the window is a retry of a counted request and is free."""
    key = digest(kind + '\0' + who)
    lock([key])
    retry = None if retry_key is None else digest(f'{kind}-retry\0{who}\0{retry_key}')
    if retry and count(retry):
        return True
    if count(key) >= limit:
        return False
    failed([key] if retry is None else [key, retry])
    return True


def forget(account):
    """Clear the failures counted against one account, once its owner has proved who they are."""
    LoginAttempt.objects.filter(key=account_key(account)).delete()
