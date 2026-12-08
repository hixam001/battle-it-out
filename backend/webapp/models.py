# SPDX-License-Identifier: AGPL-3.0-only
import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.fields.json import KeyTextTransform

from backend.match_orchestrator import match_store as MS, replays as P
from backend.match_orchestrator.incident_store import INCIDENT_ACTIONS, INCIDENT_SOURCES
from backend.notifications.store import RECORD_SECTIONS, SCHEMA as NOTIFICATION_SCHEMA
from backend.registration import registration as G
from backend.submission_registry import registry as R
from backend.tournaments import tournaments as T
from backend.work_queue import jobs as J

from .fields import LegacyJsonField

class Identity(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    role = models.CharField(max_length=16, choices=[('participant', 'Participant'), ('organizer', 'Organizer')])
    roster_user_id = models.CharField(max_length=128, unique=True, null=True, blank=True)

class SecondFactor(models.Model):
    """A staff account's authenticator secret (CN-230). `pending_secret` waits for its first code."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True)
    secret = models.CharField(max_length=64, blank=True)
    pending_secret = models.CharField(max_length=64, blank=True)
    confirmed_at = models.DateTimeField(null=True)
    last_step = models.BigIntegerField(default=0)
    backup_digests = models.JSONField(default=list)


class OrganizerAssignment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    tournament_id = models.CharField(max_length=128, db_index=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    assigned_by = models.CharField(max_length=128, null=True)
    revoked_by = models.CharField(max_length=128, null=True)
    revoked_at = models.DateTimeField(null=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'tournament_id'], condition=Q(active=True), name='one_live_assignment')]


class UserAccess(models.Model):
    """Revision of one account's role grant, compared with `expected_version` on replacement."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, primary_key=True)
    version = models.PositiveIntegerField(default=1)


class TournamentAccess(models.Model):
    tournament_id = models.CharField(max_length=128, primary_key=True)
    version = models.PositiveIntegerField(default=1)


class NotificationState(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    metadata = models.JSONField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name='single_notification_state'),
            models.CheckConstraint(
                condition=Q(metadata__has_key='schema', metadata__schema=NOTIFICATION_SCHEMA),
                name='notification_state_schema',
            ),
            models.CheckConstraint(condition=Q(metadata__audit=[]), name='notification_audit_has_empty_marker'),
        ]


class NotificationAuditEvent(models.Model):
    sequence = models.PositiveBigIntegerField(primary_key=True)
    data = models.JSONField()


class NotificationStoreRecord(models.Model):
    state = models.ForeignKey(NotificationState, on_delete=models.PROTECT, db_index=False)
    section = models.CharField(max_length=16)
    record_key = models.CharField(max_length=128)
    data = models.JSONField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(section__in=RECORD_SECTIONS),
                name='notification_store_record_section',
            ),
            models.UniqueConstraint(fields=['section', 'record_key'], name='one_notification_store_record'),
        ]


class Dispute(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tournament_id = models.CharField(max_length=128)
    series_id = models.CharField(max_length=128)
    team_id = models.CharField(max_length=80)
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    title = models.CharField(max_length=160)
    description = models.TextField()
    status = models.CharField(max_length=24, default='open')
    version = models.PositiveIntegerField(default=1)
    resolution = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class DisputeEvent(models.Model):
    dispute = models.ForeignKey(Dispute, on_delete=models.PROTECT, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=24)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class PendingDisputeNotice(models.Model):
    event = models.OneToOneField(DisputeEvent, on_delete=models.CASCADE, primary_key=True)


class AuditEvent(models.Model):
    actor_id_text = models.CharField(max_length=128)
    tournament_id = models.CharField(max_length=128, blank=True)
    action = models.CharField(max_length=80)
    detail = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    # Set on a copy of an entry that lived in records a permanent tournament deletion removes (CN-150).
    retained_source = models.CharField(max_length=16, blank=True, default='')
    retained_id = models.CharField(max_length=300, blank=True, default='')
    occurred_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=['retained_id'], condition=~Q(retained_id=''), name='one_retained_audit_item')]

class Receipt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    key = models.CharField(max_length=128)
    fingerprint = models.CharField(max_length=64)
    body = models.JSONField()
    status_code = models.PositiveSmallIntegerField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'key'], name='one_request_receipt')]

class AccountDeletion(models.Model):
    """A participant's request to delete their account (SRD-065). One unfinished request per account."""
    PENDING, EXECUTING, EXECUTED, CANCELLED = 'pending', 'executing', 'executed', 'cancelled'
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    status = models.CharField(max_length=16, default=PENDING, choices=[
        (value, value.title()) for value in (PENDING, EXECUTING, EXECUTED, CANCELLED)])
    requested_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=['user'], condition=Q(status__in=('pending', 'executing')), name='one_unfinished_account_deletion')]


class LoginAttempt(models.Model):
    key = models.CharField(max_length=64, db_index=True)
    at = models.DateTimeField(auto_now_add=True)


class AccountVerification(models.Model):
    """An account whose official email awaits proof, or has proved it. Operator-linked accounts have no row."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, primary_key=True)
    requested_at = models.DateTimeField(auto_now=True)
    verified_at = models.DateTimeField(null=True)


class EmailAlertReceipt(models.Model):
    delivery_id = models.CharField(max_length=26, primary_key=True)
    received_at = models.FloatField()

    class Meta:
        constraints = [models.CheckConstraint(
            condition=Q(delivery_id__regex=r'^n-[0-9a-f]{24}$'), name='email_alert_receipt_delivery_id',
        )]


class WorkQueueState(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    metadata = models.JSONField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name='single_work_queue_state'),
            models.CheckConstraint(
                condition=Q(metadata__has_keys=('schema', 'seq', 'incidents'), metadata__schema=J.SCHEMA),
                name='work_queue_state_schema',
            ),
        ]


class WorkQueueRecord(models.Model):
    state = models.ForeignKey(WorkQueueState, on_delete=models.PROTECT, db_index=False)
    section = models.CharField(max_length=4)
    record_key = models.CharField(max_length=128)
    data = models.JSONField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(section='jobs'), name='work_queue_record_section'),
            models.UniqueConstraint(fields=['section', 'record_key'], name='one_work_queue_record'),
            models.CheckConstraint(
                condition=Q(data__has_keys=('key', 'status'), data__status__in=(J.QUEUED, J.RUNNING, J.DONE, J.DEAD)),
                name='work_queue_record_status',
            ),
            models.UniqueConstraint(
                KeyTextTransform('key', 'data'), condition=Q(data__status__in=(J.QUEUED, J.RUNNING)),
                name='one_live_work_queue_job_key',
            ),
        ]


class TournamentState(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    metadata = models.JSONField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name='single_tournament_state'),
            models.CheckConstraint(
                condition=Q(metadata__has_keys=('schema', 'audit'), metadata__schema=T.SCHEMA),
                name='tournament_state_schema',
            ),
            models.CheckConstraint(condition=Q(metadata__audit=[]), name='tournament_audit_has_empty_marker'),
        ]


class TournamentAuditEvent(models.Model):
    sequence = models.PositiveBigIntegerField(primary_key=True)
    data = models.JSONField()


class TournamentStoreRecord(models.Model):
    state = models.ForeignKey(TournamentState, on_delete=models.PROTECT, db_index=False)
    section = models.CharField(max_length=16)
    record_key = models.CharField(max_length=257)
    data = models.JSONField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(section__in=(*T.TOURNAMENT_SECTIONS, *T.TOURNAMENT_OPTIONAL_SECTIONS)),
                name='tournament_store_record_section',
            ),
            models.UniqueConstraint(fields=['section', 'record_key'], name='one_tournament_store_record'),
            models.CheckConstraint(
                condition=~Q(section='tournaments') | Q(data__has_key='status', data__status__in=T.STATUSES),
                name='tournament_store_record_status',
            ),
        ]


class RegistrationState(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    metadata = LegacyJsonField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name='single_registration_state'),
        ]


class RegistrationAuditEvent(models.Model):
    sequence = models.PositiveBigIntegerField(primary_key=True)
    data = LegacyJsonField()


class RegistrationStoreRecord(models.Model):
    state = models.ForeignKey(RegistrationState, on_delete=models.PROTECT, db_index=False)
    section = models.CharField(max_length=11)
    record_key = models.CharField(max_length=40)
    data = LegacyJsonField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(section__in=G.REGISTRATION_SECTIONS),
                                   name='registration_store_record_section'),
            models.UniqueConstraint(fields=['section', 'record_key'], name='one_registration_store_record'),
        ]


class SubmissionRegistryState(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    metadata = LegacyJsonField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name='single_submission_registry_state'),
        ]


class SubmissionAuditEvent(models.Model):
    sequence = models.PositiveBigIntegerField(primary_key=True)
    data = LegacyJsonField()


class SubmissionRegistryStoreRecord(models.Model):
    state = models.ForeignKey(SubmissionRegistryState, on_delete=models.PROTECT, db_index=False)
    section = models.CharField(max_length=11)
    record_key = models.CharField(max_length=64)
    data = LegacyJsonField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(section__in=R.REGISTRY_SECTIONS),
                name='submission_registry_record_section',
            ),
            models.UniqueConstraint(fields=['section', 'record_key'], name='one_submission_registry_record'),
        ]


class ReplayIndexState(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    metadata = LegacyJsonField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name='single_replay_index_state'),
        ]


class ReplayIndexRecord(models.Model):
    state = models.ForeignKey(ReplayIndexState, on_delete=models.PROTECT, db_index=False)
    section = models.CharField(max_length=11)
    record_key = models.CharField(max_length=128)
    data = LegacyJsonField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(section__in=P.REPLAY_INDEX_SECTIONS),
                name='replay_index_record_section',
            ),
            models.UniqueConstraint(fields=['section', 'record_key'], name='one_replay_index_record'),
        ]


class MatchOrchestrationState(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    metadata = LegacyJsonField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name='single_match_orchestration_state'),
        ]


class MatchOrchestrationRecord(models.Model):
    state = models.ForeignKey(MatchOrchestrationState, on_delete=models.PROTECT, db_index=False)
    section = models.CharField(max_length=9)
    record_key = models.CharField(max_length=128)
    data = LegacyJsonField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(section__in=(*MS.MATCH_SECTIONS, *MS.MATCH_OPTIONAL_SECTIONS)),
                name='match_orchestration_record_section',
            ),
            models.UniqueConstraint(fields=['section', 'record_key'], name='one_match_orchestration_record'),
        ]


class SeriesAuditEvent(models.Model):
    series_id = models.CharField(max_length=128)
    sequence = models.PositiveBigIntegerField()
    data = LegacyJsonField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['series_id', 'sequence'], name='one_series_audit_event')]


class IncidentAuditEvent(models.Model):
    source = models.CharField(max_length=12)
    incident_id = models.CharField(max_length=128)
    action = models.CharField(max_length=12)
    data = LegacyJsonField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['source', 'incident_id', 'action'], name='one_incident_audit_action'),
            models.CheckConstraint(condition=Q(source__in=INCIDENT_SOURCES), name='incident_audit_source'),
            models.CheckConstraint(condition=Q(action__in=INCIDENT_ACTIONS), name='incident_audit_action'),
        ]
