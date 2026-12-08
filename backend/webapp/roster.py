# SPDX-License-Identifier: AGPL-3.0-only
"""Current staff scope for the existing official roster operations."""
import io
import json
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
from backend.registration import spreadsheet as S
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


def _spreadsheet_request(request):
    """The uploaded file's rows, the column choice (or a guess) and what to do with them."""
    data = request.data
    allowed = {'file', 'mapping', 'apply', 'replace_codes'}
    if (request.content_type.partition(';')[0].strip().lower() != 'multipart/form-data' or set(data) - allowed
            or any(len(data.getlist(key)) != 1 for key in data) or 'file' not in request.FILES
            or any(data.get(key, 'false') not in ('true', 'false') for key in ('apply', 'replace_codes'))):
        raise ValidationError('Upload one .xlsx or .csv file.')
    upload = request.FILES['file']
    raw = upload.read(S.MAX_BYTES + 1)
    if len(raw) > S.MAX_BYTES:
        raise RosterTooLarge()
    table = S.read_table(upload.name, raw)
    if 'mapping' in data:
        try:
            mapping = json.loads(data['mapping'])
        except (ValueError, RecursionError) as exc:
            raise ValidationError('The column choice is not valid.') from exc
    else:
        mapping = S.suggest_mapping(table[0][1])
    return table, mapping, data.get('apply') == 'true', data.get('replace_codes') == 'true'


def _codes_for(reg, who, tid, plan, replace_codes):
    """Issue the codes of the sheet's people and describe each one for the invitation sheet."""
    people = {m['email']: (team['team_name'], m['name']) for team in plan['teams'] for m in team['members']}
    entries = {e['id']: e for e in G.list_roster(reg, who, tid) if e['email'] in people}
    waiting = [eid for eid, e in entries.items() if e['status'] == G.UNREGISTERED]
    result = {'codes': [], 'registered': len(entries) - len(waiting), 'already_had_code': 0,
              'codes_unavailable': None}
    if not waiting:
        return result
    try:
        outcome = G.issue_codes(reg, who, tid, waiting)
        issued = outcome['issued']
        had = [item['entry_id'] for item in outcome['skipped']]
        if replace_codes and had:
            replaced = G.reissue_codes(reg, who, tid, had, 'Invitation sheet made again', confirm=True)
            issued += replaced
            had = [eid for eid in had if eid not in {item['entry_id'] for item in replaced}]
    except G.Conflict as exc:
        result['codes_unavailable'] = str(exc)
        return result
    result['already_had_code'] = len(had)
    for item in issued:
        email = entries[item['entry_id']]['email']
        team_name, name = people[email]
        result['codes'].append({'entry_id': item['entry_id'], 'code_id': item['code_id'], 'code': item['code'],
                                'email': email, 'name': name, 'team_name': team_name})
    return result


@api_view(['POST'])
@parser_classes([MultiPartParser])
def import_spreadsheet(request, tid):
    """Preview a form response sheet, or (with `apply`) add its people and return their invitation codes."""
    def action(reg, who):
        table, mapping, apply, replace_codes = _spreadsheet_request(request)
        columns = table[0][1]
        if not apply and (mapping.get('team') is None or not mapping.get('members')):
            return {'columns': columns, 'mapping': mapping, 'applied': False, 'teams': [], 'new_participants': 0,
                    'problems': [], 'notes': [], 'not_in_sheet': 0}
        plan = S.plan(table, mapping, G.list_roster(reg, who, tid), tid)
        summary = {'columns': columns, 'mapping': mapping, 'applied': apply, 'teams': plan['teams'],
                   'new_participants': len(plan['rows']), 'problems': plan['problems'], 'notes': plan['notes'],
                   'not_in_sheet': plan['not_in_sheet']}
        if not apply:
            return summary
        key = request.headers.get('Idempotency-Key', '')
        if not R.KEY_RE.fullmatch(key):
            raise ValidationError('A safe Idempotency-Key of 1–128 characters is required.')
        if replace_codes and who.role != 'admin':
            raise PermissionDenied('Only an Admin can replace codes.')
        added = {'created': 0, 'rejected': []}
        if plan['rows']:
            outcome = G.import_roster(reg, who, tid, plan['rows'], source_filename='form-responses',
                                      idempotency_key=key)
            added = {'created': outcome['created'],
                     'rejected': [{'email': plan['rows'][item['row'] - 1]['email'], 'reason': item['reason']}
                                  for item in outcome['rejected']]}
        return {**summary, **added, **_codes_for(reg, who, tid, plan, replace_codes)}

    response = _apply(request, tid, action, write=True)
    if response.status_code == 200 and response.data.get('codes'):
        deliver_codes(tid, [(item, item['entry_id']) for item in response.data['codes']])
    return response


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
