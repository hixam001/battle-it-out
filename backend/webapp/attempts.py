# SPDX-License-Identifier: AGPL-3.0-only
"""The PostgreSQL failed-password limiter shared by sign-in and registration. Only digests are stored."""
import hashlib
from datetime import timedelta

from django.db import connection
from django.utils import timezone

from .models import LoginAttempt

WINDOW = timedelta(minutes=15)
LIMIT = 10


def keys(request, account):
    return sorted(hashlib.sha256(value.encode()).hexdigest() for value in
                  ('source\0' + request.META.get('REMOTE_ADDR', ''), 'account\0' + account.casefold()))


def lock(items):
    """Serialize the limit check and the failure count, in stable order, until the transaction ends."""
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            for key in items:
                cursor.execute('SELECT pg_advisory_xact_lock(%s)', [int(key[:15], 16)])


def limited(items):
    since = timezone.now() - WINDOW
    LoginAttempt.objects.filter(at__lt=since).delete()
    return any(LoginAttempt.objects.filter(key=key, at__gte=since).count() >= LIMIT for key in items)


def failed(items):
    LoginAttempt.objects.bulk_create([LoginAttempt(key=key) for key in items])
