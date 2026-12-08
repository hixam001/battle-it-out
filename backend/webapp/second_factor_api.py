# SPDX-License-Identifier: AGPL-3.0-only
"""Set-up of a staff account's authenticator code (CN-230). The check itself is in `second_factor`."""
import secrets
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import PermissionDenied, ValidationError

from . import attempts
from . import second_factor as SF
from .json_input import SafeJSONParser
from .models import SecondFactor
from .views import body_fields, private

ISSUER = 'Battle It Out'


def _staff_only(request):
    if not SF.is_staff_account(request.user):
        raise PermissionDenied('Authenticator codes are for Admin and Organizer accounts.')
    if SF.pending(request) == 'verify':
        raise PermissionDenied('Sign in again with your authenticator code.')


def _limited():
    return private({'error': {'message': 'Too many attempts. Try again later.'}}, 429)


@sensitive_variables()
@api_view(['GET', 'POST'])
@parser_classes([SafeJSONParser])
def status(request):
    """GET the account's state. POST the password to get a new secret, which `confirm` then activates."""
    user = request.user
    if request.method == 'GET':
        factor = SF.enrolled(user)
        return private({'applies': SF.is_staff_account(user), 'enabled': factor is not None,
                        'required': bool(settings.BIO_STAFF_SECOND_FACTOR), 'pending': SF.pending(request),
                        'backup_codes_left': len(factor.backup_digests) if factor else 0})
    _staff_only(request)
    password = body_fields(request, ('password',), ('password',))['password']
    if not isinstance(password, str) or not 0 < len(password) <= 256:
        raise ValidationError('Enter your password.')
    keys = attempts.keys(request, user.get_username())
    with transaction.atomic():
        attempts.lock(keys)
        if attempts.limited(keys):
            return _limited()
        account = get_user_model().objects.select_for_update().get(pk=user.pk)
        if not account.check_password(password):
            attempts.failed(keys)
            return private({'error': {'message': 'The password is not right.'}}, 400)
        secret = SF.new_secret()
        SecondFactor.objects.update_or_create(user=account, defaults={'pending_secret': secret})
    label = quote(f'{ISSUER}:{account.get_username()}')
    return private({'secret': secret,
                    'uri': f'otpauth://totp/{label}?secret={secret}&issuer={quote(ISSUER)}'
                           f'&algorithm=SHA1&digits={SF.DIGITS}&period={SF.STEP}'})


@sensitive_variables()
@api_view(['POST'])
@parser_classes([SafeJSONParser])
def confirm(request):
    """Prove the app holds the new secret. Returns the backup codes, once."""
    _staff_only(request)
    code = body_fields(request, ('code',), ('code',))['code']
    if not isinstance(code, str) or len(code) > 16:
        raise ValidationError('Enter the six-digit code.')
    user = request.user
    keys = attempts.keys(request, user.get_username())
    with transaction.atomic():
        attempts.lock(keys)
        if attempts.limited(keys):
            return _limited()
        factor = SecondFactor.objects.select_for_update().filter(user=user).first()
        if factor is None or not factor.pending_secret:
            return private({'error': {'message': 'Start the set-up again.'}}, 409)
        step = SF.matching_step(factor.pending_secret, code.replace(' ', ''), 0)
        if step is None:
            attempts.failed(keys)
            return private({'error': {'message': 'That code is not right. Check the time on your phone.'}}, 400)
        codes = ['-'.join(''.join(secrets.choice(SF.BACKUP_ALPHABET) for _ in range(5)) for _ in range(2))
                 for _ in range(SF.BACKUP_CODES)]
        factor.secret, factor.pending_secret = factor.pending_secret, ''
        factor.confirmed_at, factor.last_step = timezone.now(), step
        factor.backup_digests = [SF.backup_digest(c) for c in codes]
        factor.save()
        SF.audit(user, 'second_factor_enabled')
    request.session.cycle_key()
    SF.mark_checked(request, factor)
    return private({'backup_codes': codes, 'csrf': get_token(request._request)})
