# SPDX-License-Identifier: AGPL-3.0-only
from django.db import migrations, models

from backend.webapp.fields import LegacyJsonField


STORES = (
    ('NotificationState', 'NotificationAuditEvent', []),
    ('RegistrationState', 'RegistrationAuditEvent', None),
    ('SubmissionRegistryState', 'SubmissionAuditEvent', None),
)
AUDIT_TABLES = ('webapp_notificationauditevent', 'webapp_registrationauditevent', 'webapp_submissionauditevent')


def storages(apps, schema_editor):
    pairs = [(apps.get_model('webapp', state), apps.get_model('webapp', event), marker)
             for state, event, marker in STORES]
    tables = ', '.join(schema_editor.quote_name(state._meta.db_table) for state, _, _ in pairs)
    schema_editor.execute(f'LOCK TABLE {tables} IN ACCESS EXCLUSIVE MODE')
    return pairs


def move_history(apps, schema_editor):
    alias = schema_editor.connection.alias
    for state_model, event_model, marker in storages(apps, schema_editor):
        states = state_model.objects.using(alias)
        state = states.filter(pk=1).first()
        if state is None:
            continue
        events = state.metadata['audit']
        event_model.objects.using(alias).bulk_create([
            event_model(sequence=sequence, data=event) for sequence, event in enumerate(events)
        ], batch_size=1000)
        states.filter(pk=1).update(metadata={**state.metadata, 'audit': marker})


def restore_history(apps, schema_editor):
    alias = schema_editor.connection.alias
    for state_model, event_model, _ in storages(apps, schema_editor):
        states = state_model.objects.using(alias)
        state = states.filter(pk=1).first()
        if state is None:
            continue
        events = event_model.objects.using(alias).order_by('sequence').values_list('data', flat=True)
        states.filter(pk=1).update(metadata={**state.metadata, 'audit': list(events)})


class Migration(migrations.Migration):
    dependencies = [('webapp', '0016_tournament_audit_history')]

    operations = [
        migrations.CreateModel(
            name='NotificationAuditEvent',
            fields=[
                ('sequence', models.PositiveBigIntegerField(primary_key=True, serialize=False)),
                ('data', models.JSONField()),
            ],
        ),
        migrations.CreateModel(
            name='RegistrationAuditEvent',
            fields=[
                ('sequence', models.PositiveBigIntegerField(primary_key=True, serialize=False)),
                ('data', LegacyJsonField()),
            ],
        ),
        migrations.CreateModel(
            name='SubmissionAuditEvent',
            fields=[
                ('sequence', models.PositiveBigIntegerField(primary_key=True, serialize=False)),
                ('data', LegacyJsonField()),
            ],
        ),
        migrations.RunPython(move_history, restore_history),
        migrations.AddConstraint(
            model_name='notificationstate',
            constraint=models.CheckConstraint(condition=models.Q(metadata__audit=[]),
                                              name='notification_audit_has_empty_marker'),
        ),
        migrations.RunSQL(
            [f'''CREATE TRIGGER immutable_history BEFORE UPDATE OR DELETE ON {table}
                 FOR EACH ROW EXECUTE FUNCTION bio_reject_history_change()''' for table in AUDIT_TABLES],
            [f'DROP TRIGGER immutable_history ON {table}' for table in AUDIT_TABLES],
        ),
    ]
