# SPDX-License-Identifier: AGPL-3.0-only
from django.db import migrations, models

from backend.webapp.fields import LegacyJsonField


STORES = (
    ('match', 'MatchOrchestrationState'),
    ('queue', 'WorkQueueState'),
    ('replay', 'ReplayIndexState'),
)
OPENING = ('id', 'created_at', 'incident_type', 'match_id', 'tournament_id', 'job_id', 'job_kind', 'attempt_count')
RESOLUTION = ('resolved_at', 'resolved_by', 'resolution_reason')


def legacy_events(apps, schema_editor):
    alias = schema_editor.connection.alias
    pairs = [(source, apps.get_model('webapp', model)) for source, model in STORES]
    tables = ', '.join(schema_editor.quote_name(model._meta.db_table) for _, model in pairs)
    schema_editor.execute(f'LOCK TABLE {tables} IN ACCESS EXCLUSIVE MODE')
    for source, model in pairs:
        metadata = model.objects.using(alias).filter(pk=1).values_list('metadata', flat=True).first()
        if metadata is None:
            continue
        for incident in metadata['incidents']:
            incident_id = incident['id']
            yield (source, incident_id, 'opened'), {key: incident[key] for key in OPENING if key in incident}
            if incident.get('resolved_at'):
                yield (source, incident_id, 'resolved'), {key: incident[key] for key in RESOLUTION if key in incident}


def copy_history(apps, schema_editor):
    events = apps.get_model('webapp', 'IncidentAuditEvent').objects.using(schema_editor.connection.alias)
    events.bulk_create([
        events.model(source=source, incident_id=incident_id, action=action, data=data)
        for (source, incident_id, action), data in legacy_events(apps, schema_editor)
    ], batch_size=1000)


def verify_rollback(apps, schema_editor):
    expected = dict(legacy_events(apps, schema_editor))
    events = apps.get_model('webapp', 'IncidentAuditEvent').objects.using(schema_editor.connection.alias)
    for source, incident_id, action, data in events.values_list('source', 'incident_id', 'action', 'data').iterator():
        if expected.get((source, incident_id, action)) != data:
            raise RuntimeError('Migration rollback would discard retained incident audit history.')


class Migration(migrations.Migration):
    dependencies = [('webapp', '0018_series_audit_history')]

    operations = [
        migrations.CreateModel(
            name='IncidentAuditEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('source', models.CharField(max_length=12)),
                ('incident_id', models.CharField(max_length=128)),
                ('action', models.CharField(max_length=12)),
                ('data', LegacyJsonField()),
            ],
            options={'constraints': [
                models.UniqueConstraint(fields=('source', 'incident_id', 'action'), name='one_incident_audit_action'),
                models.CheckConstraint(condition=models.Q(source__in=('match', 'queue', 'replay')),
                                       name='incident_audit_source'),
                models.CheckConstraint(condition=models.Q(action__in=('opened', 'resolved')),
                                       name='incident_audit_action'),
            ]},
        ),
        migrations.RunPython(copy_history, verify_rollback),
        migrations.RunSQL(
            '''CREATE TRIGGER immutable_history BEFORE UPDATE OR DELETE ON webapp_incidentauditevent
               FOR EACH ROW EXECUTE FUNCTION bio_reject_history_change()''',
            'DROP TRIGGER immutable_history ON webapp_incidentauditevent',
        ),
    ]
