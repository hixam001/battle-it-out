# SPDX-License-Identifier: AGPL-3.0-only
"""Send committed dispute status changes through the participant notification outbox."""
import logging

from django.contrib.auth import get_user_model
from django.db import DatabaseError, transaction

from backend.match_orchestrator.store import StoreError
from backend.notifications import notifications as N
from backend.registration import registration as G
from backend.tournaments import tournaments as T
from . import domain as D
from .models import Identity, PendingDisputeNotice

logger = logging.getLogger(__name__)


def queue(event):
    PendingDisputeNotice.objects.create(event=event)
    transaction.on_commit(lambda: publish(event.pk), robust=True)


def publish(event_id):
    try:
        return _publish(event_id)
    except (DatabaseError, N.NotificationError, OSError, StoreError):
        logger.warning('Dispute status notice publication is pending.')
        return 'pending'


@transaction.atomic
def _publish(event_id):
    pending = PendingDisputeNotice.objects.select_for_update().filter(pk=event_id).first()
    if pending is None:
        return 'skipped'
    event = pending.event
    dispute = event.dispute
    tid = dispute.tournament_id
    rt = D.runtime()

    # Use the account locks also taken by account deletion, link and role updates.
    roster_ids = G.verified_accounts_by_team(rt.registration, tid).get(dispute.team_id, ())
    users = get_user_model().objects.select_for_update(of=('self',)).filter(
        is_active=True, is_superuser=False, identity__role='participant', identity__roster_user_id__in=roster_ids)
    user_ids = list(users.order_by('pk').values_list('pk', flat=True))
    published = 'skipped'
    with rt.tournaments.store.transaction() as state:
        tournament = state['tournaments'].get(tid)
        if tournament and tournament['status'] != T.DELETED:
            current = G.verified_accounts_by_team(rt.registration, tid).get(dispute.team_id, ())
            recipients = list(Identity.objects.filter(
                user_id__in=user_ids, role='participant', roster_user_id__in=current,
            ).values_list('roster_user_id', flat=True))
            if recipients:
                N.notify(rt.notifications, 'dispute_status_changed', tid, recipients, {},
                         event_key=f'dispute-status:{event.pk}', now=event.created_at.timestamp)
                published = 'published'
    pending.delete()
    return published
