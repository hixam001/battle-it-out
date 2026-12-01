# SPDX-License-Identifier: AGPL-3.0-only
"""The PostgreSQL attempt limiter of sign-in, registration and password reset. Only digests are stored."""
import hashlib
from datetime import timedelta

from django.db import connection
from django.utils import timezone

from .models import LoginAttempt

WINDOW = timedelta(minutes=15)
LIMIT = 10


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def keys(request, account):
    return sorted(digest(value) for value in
                  ('source\0' + request.META.get('REMOTE_ADDR', ''), 'account\0' + account.casefold()))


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


def forget(account):
    """Clear the failures counted against one account, once its owner has proved who they are."""
    LoginAttempt.objects.filter(key=digest('account\0' + account.casefold())).delete()
