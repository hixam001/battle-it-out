# SPDX-License-Identifier: AGPL-3.0-only
"""Current staff scope for the existing official roster operations."""
import io
import logging
from datetime import UTC, datetime

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import (
    APIException, NotAuthenticated, NotFound, PermissionDenied, ValidationError,
)
from rest_framework.parsers import BaseParser, JSONParser, MultiPartParser

from backend.registration import registration as G
from backend.submission_registry import registry as R
from backend.tournaments import tournaments as T
from .json_input import SafeJSONParser
from . import domain as D, paging
from .delivery import hand_over
from .views import body_fields, private

logger = logging.getLogger(__name__)


class RosterTooLarge(APIException):
    status_code = 413
    default_detail = 'The roster exceeds the interim 1 MiB limit.'


class RosterJSONParser(BaseParser):
    media_type = JSONParser.media_type

    def parse(self, stream, media_type=None, parser_context=None):
        raw = stream.read(G.MAX_CSV_BYTES + 1)
        if len(raw) > G.MAX_CSV_BYTES:
            raise RosterTooLarge()
        return SafeJSONParser().parse(io.BytesIO(raw), media_type, parser_context)


def _apply(request, tid, action, *, write=False):
    who, _ = D.tournament(request.user, tid, staff=True)
    registration = D.runtime().registration
    try:
        if write:
            with transaction.atomic():
                users = get_user_model().objects.select_for_update()
                current = users.filter(pk=request.user.pk, is_active=True).first()
                if current is None:
                    raise NotAuthenticated()
                who, _ = D.tournament(current, tid, staff=True)
                result = action(registration, who)
        else:
            result = action(registration, who)
        return private(result)
    except G.NotFound as exc:
        raise NotFound() from exc
    except G.Forbidden as exc:
        raise PermissionDenied() from exc
    except G.Invalid as exc:
        raise ValidationError(str(exc)) from exc
    except G.Conflict as exc:
        return private({'error': {'message': str(exc)}}, 409)


def _import_rows(request):
    if request.content_type.partition(';')[0].strip().lower() == 'multipart/form-data':
        if set(request.data) != {'file'} or len(request.data.getlist('file')) != 1 or 'file' not in request.FILES:
            raise ValidationError('Upload one roster CSV file.')
        raw = request.FILES['file'].read(G.MAX_CSV_BYTES + 1)
        if len(raw) > G.MAX_CSV_BYTES:
            raise RosterTooLarge()
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError as exc:
            raise ValidationError('The roster CSV must use UTF-8 encoding.') from exc
        return G.parse_csv(text), 'roster.csv'
    data = body_fields(request, ('rows',), ('rows',))
    return data['rows'], 'roster.json'


@api_view(['GET'])
def roster(request, tid):
    limit, offset = paging.window(request)

    def listing(reg, who):
        items, following = paging.page(G.list_roster(reg, who, tid), limit, offset)
        return {'items': items, 'next_offset': following}

    return _apply(request, tid, listing)


@api_view(['GET'])
def report(request, tid):
    return _apply(request, tid, lambda reg, who: G.report(reg, who, tid))


@api_view(['POST'])
@parser_classes([RosterJSONParser, MultiPartParser])
def import_roster(request, tid):
    def action(reg, who):
        key = request.headers.get('Idempotency-Key', '')
        if not R.KEY_RE.fullmatch(key):
            raise ValidationError('A safe Idempotency-Key of 1–128 characters is required.')
        rows, filename = _import_rows(request)
        return G.import_roster(reg, who, tid, rows, source_filename=filename, idempotency_key=key)

    return _apply(request, tid, action, write=True)


@api_view(['PATCH'])
@parser_classes([RosterJSONParser])
def correct_entry(request, tid, entry_id):
    def action(reg, who):
        fields = ('email', 'team_key', 'team_name', 'member_number', 'role_label', 'expected_version')
        data = body_fields(request, fields, ('expected_version',))
        version = data['expected_version']
        if type(version) is not int or version < 1:
            raise ValidationError('expected_version must be a positive whole number.')
        return G.correct_entry(reg, who, tid, entry_id,
                               {k: v for k, v in data.items() if k != 'expected_version'},
                               expected_version=version)

    return _apply(request, tid, action, write=True)


@api_view(['GET', 'POST'])
@parser_classes([RosterJSONParser])
def invitation_codes(request, tid):
    if request.method == 'GET':
        limit, offset = paging.window(request)

        def listing(reg, who):
            items, following = paging.page(G.list_codes(reg, who, tid), limit, offset)
            return {'items': [{key: value for key, value in item.items() if key != 'reason'} for item in items],
                    'next_offset': following}

        return _apply(request, tid, listing)

    def issue(reg, who):
        fields = ('roster_entry_ids',)
        ids = body_fields(request, fields, fields)['roster_entry_ids']
        if not isinstance(ids, list) or not 1 <= len(ids) <= G.MAX_ENTRIES or not all(
                isinstance(entry, str) and R.KEY_RE.fullmatch(entry) for entry in ids):
            raise ValidationError(f'Provide 1–{G.MAX_ENTRIES} valid roster entry IDs.')
        return G.issue_codes(reg, who, tid, ids)

    response = _apply(request, tid, issue, write=True)
    if response.status_code == 200:
        deliver_codes(tid, [(item, item['entry_id']) for item in response.data['issued']])
    return response


def deliver_codes(tid, issued):
    """After the codes are stored, hand each to the configured sender and note the outcome on its response item."""
    if not settings.BIO_INVITATION_SENDER or not issued:
        return
    for item, _ in issued:
        item['delivery'] = 'failed'
    try:
        rt = D.runtime()
        entries = rt.registration.store.snapshot()['tournaments'][tid]['entries']
        deadline = rt.tournaments.store.snapshot()['tournaments'][tid]['deadlines'][T.REGISTRATION]
        expires_at = datetime.fromtimestamp(deadline, UTC).isoformat().replace('+00:00', 'Z')
        for item, entry_id in issued:
            item['delivery'] = hand_over(settings.BIO_INVITATION_SENDER, email=entries[entry_id]['email'],
                                         tournament_id=tid, code=item['code'], expires_at=expires_at)
    except Exception as exc:
        # This response holds the only plaintext copy of codes already stored; it must still be returned.
        logger.error('Invitation delivery stopped: %s', type(exc).__name__)


@api_view(['POST'])
@parser_classes([RosterJSONParser])
def change_invitation_code(request, tid, code_id, *, operation):
    def action(reg, who):
        if who.role != 'admin':
            raise PermissionDenied('Admin access is required.')
        fields = ('confirm', 'reason')
        data = body_fields(request, fields, fields)
        return operation(reg, who, tid, code_id, data['reason'], confirm=data['confirm'])

    response = _apply(request, tid, action, write=True)
    if response.status_code == 200 and 'code' in response.data:  # a replacement; revocation returns no code
        codes = D.runtime().registration.store.snapshot()['tournaments'][tid]['codes']
        deliver_codes(tid, [(response.data, codes[response.data['code_id']]['entry_id'])])
    return response


@api_view(['GET', 'DELETE'])
@parser_classes([RosterJSONParser])
def team_profile(request, tid, team):
    if request.method == 'DELETE':
        return change_team(request, tid, team, G.delete_team)
    who, _ = D.tournament(request.user, tid)
    try:
        profile = G.team_view(D.runtime().registration, who, tid, team)
    except G.NotFound as exc:
        raise NotFound() from exc
    return private(profile)


def change_team(request, tid, team, operation):
    def action(reg, who):
        fields = ('confirm', 'reason')
        data = body_fields(request, fields, fields)
        return operation(reg, who, tid, team, data['reason'], confirm=data['confirm'])

    return _apply(request, tid, action, write=True)


@api_view(['POST'])
@parser_classes([RosterJSONParser])
def restore_team(request, tid, team):
    return change_team(request, tid, team, G.restore_team)
