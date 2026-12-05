# SPDX-License-Identifier: AGPL-3.0-only
"""The qualification cutoff draw over HTTP (SRD-027, BIO-303; CN-169, CN-173)."""
from django.db import transaction
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import ValidationError

from backend.notifications.sources import publish_qualification_notices
from backend.registration import registration as G
from backend.tournaments import tournaments as T
from . import domain as D
from .json_input import SafeJSONParser
from .round_actions import conflict, locked_scope
from .views import body_fields, private


@api_view(['GET', 'POST'])
@parser_classes([SafeJSONParser])
def qualification_draw(request, tid):
    runtime = D.runtime()
    if request.method == 'GET':
        who, _ = D.tournament(request.user, tid)
        return private({'draw': T.qualification(runtime.tournaments, who, tid)})
    D.tournament(request.user, tid, staff=True)
    fields = ('teams', 'slots', 'confirm')
    body = body_fields(request, fields, fields)
    if body['confirm'] is not True:
        raise ValidationError('Confirm the qualification draw.')
    with transaction.atomic():
        actor, _ = locked_scope(request, tid)
        try:
            draw = T.draw_qualification(
                runtime.tournaments, actor, tid, body['teams'], body['slots'],
                eligible=G.registered_teams(runtime.registration, tid),
                pinned=lambda: tid in runtime.flow.registry.store.snapshot()['pins'])
        except T.Invalid as exc:
            raise ValidationError(str(exc)) from exc
        except T.Conflict as exc:
            return private(conflict(str(exc)), 409)
    publish_qualification_notices(runtime.tournaments, runtime.registration, runtime.notifications, tournament_id=tid)
    return private({'draw': draw})
