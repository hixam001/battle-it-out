# SPDX-License-Identifier: AGPL-3.0-only
"""A current-scope feed of committed staff notices."""
from datetime import datetime

from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied

from backend.tournaments import tournaments as T
from . import domain as D, paging
from .models import DisputeEvent
from .tournament_lifecycle import approval_notice_rows
from .views import private


@api_view(['GET'])
def notices(request):
    who = D.actor(request.user)
    if who.role not in ('admin', 'organizer'):
        raise PermissionDenied('Tournament staff access is required.')
    limit, offset = paging.window(request)
    tournaments = {
        tid: record for tid, record in D.runtime().tournaments.store.snapshot()['tournaments'].items()
        if record['status'] != T.DELETED and (who.role == 'admin' or tid in who.tournament_ids)
    }

    rows = []
    if who.role == 'organizer':
        for (at, tid, sequence), notice in approval_notice_rows(who, tournaments):
            rows.append(((datetime.fromisoformat(at), 'approval', tid, sequence), {
                'id': f"approval:{notice['id']}", 'kind': f"tournament_{notice['decision']}",
                'tournament_id': tid, 'tournament_name': notice['tournament_name'],
                'created_at': at, 'reason': notice['reason'],
            }))
    openings = (DisputeEvent.objects.filter(kind='opened', dispute__tournament_id__in=tournaments.keys())
                .order_by('-created_at', '-pk')
                .values_list('pk', 'dispute__tournament_id', 'dispute__title', 'created_at')[:offset + limit + 1])
    for event_id, tid, title, at in openings:
        rows.append(((at, 'dispute', '', event_id), {
            'id': f'dispute:{event_id}', 'kind': 'dispute_opened',
            'tournament_id': tid, 'tournament_name': tournaments[tid]['name'],
            'created_at': at.isoformat(), 'title': title,
        }))
    rows.sort(key=lambda row: row[0], reverse=True)
    selected, following = paging.page(rows, limit, offset)
    return private({'items': [notice for _, notice in selected], 'next_offset': following})
