# SPDX-License-Identifier: AGPL-3.0-only
"""Assignment changes and their audit records share one PostgreSQL transaction."""
from django.utils import timezone

from .models import AuditEvent, OrganizerAssignment, TournamentAccess


class RevisionConflict(Exception):
    pass


def lock_revision(tournament_id, expected_version=None):
    revision, _ = TournamentAccess.objects.select_for_update().get_or_create(tournament_id=tournament_id)
    if expected_version is not None and revision.version != expected_version:
        raise RevisionConflict('Organizer assignments changed. Reload before editing.')
    return revision


def record_change(revision, assignment, action, actor, reason):
    revision.version += 1
    revision.save(update_fields=['version'])
    return AuditEvent.objects.create(
        actor_id_text=actor, tournament_id=revision.tournament_id, action=action,
        detail={'user_id': str(assignment.user_id), 'assignment_id': str(assignment.pk),
                'version': revision.version, 'reason': reason},
    )


def assign(revision, user, actor, reason):
    assignment, created = OrganizerAssignment.objects.get_or_create(
        user=user, tournament_id=revision.tournament_id, active=True, defaults={'assigned_by': actor},
    )
    event = record_change(revision, assignment, 'organizer_assigned', actor, reason) if created else None
    return assignment, event


def revoke(revision, assignment, actor, reason):
    if not assignment.active:
        return None
    assignment.active = False
    assignment.revoked_by = actor
    assignment.revoked_at = timezone.now()
    assignment.save(update_fields=['active', 'revoked_by', 'revoked_at'])
    return record_change(revision, assignment, 'organizer_revoked', actor, reason)
