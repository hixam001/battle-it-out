# SPDX-License-Identifier: AGPL-3.0-only
from django.db import migrations, models


def copy_file_incidents(apps, schema_editor):
    alias = schema_editor.connection.alias
    schema_editor.execute('LOCK TABLE webapp_submissionregistrystate IN ACCESS EXCLUSIVE MODE')
    states = apps.get_model('webapp', 'SubmissionRegistryState').objects.using(alias)
    records = apps.get_model('webapp', 'SubmissionRegistryStoreRecord').objects.using(alias)
    events = apps.get_model('webapp', 'IncidentAuditEvent').objects.using(alias)
    metadata = states.filter(pk=1).values_list('metadata', flat=True).first()
    if metadata is None:
        return
    incident_type = 'submission_file_damaged'
    known = {row['submission_id'] for row in metadata['incidents'] if row['kind'] == incident_type}
    submissions = dict(records.filter(section='submissions', record_key__in=known).values_list('record_key', 'data'))
    additions = []
    for position, record in enumerate(metadata['incidents']):
        if record['kind'] != incident_type:
            continue
        submission = submissions.get(record['submission_id'], {})
        record.setdefault('audit_id', f'submission-file-{position}')
        record.setdefault('tournament_id', submission.get('tournament_id'))
        record.setdefault('team_id', submission.get('team_id'))
        additions.append(events.model(source='submission', incident_id=record['audit_id'], action='opened', data={
            'id': record['audit_id'], 'created_at': record['at'], 'incident_type': incident_type,
            'submission_id': record['submission_id'], 'tournament_id': record['tournament_id'], 'team_id': record['team_id'],
        }))
    if additions:
        events.bulk_create(additions, batch_size=1000)
        states.filter(pk=1).update(metadata=metadata)


def verify_rollback(apps, schema_editor):
    events = apps.get_model('webapp', 'IncidentAuditEvent').objects.using(schema_editor.connection.alias)
    if events.filter(source='submission').exists():
        raise RuntimeError('Migration rollback would discard retained submission file incident audit history.')


class Migration(migrations.Migration):
    dependencies = [('webapp', '0019_incident_audit_history')]

    operations = [
        migrations.RemoveConstraint(model_name='incidentauditevent', name='incident_audit_source'),
        migrations.AddConstraint(
            model_name='incidentauditevent',
            constraint=models.CheckConstraint(condition=models.Q(source__in=('match', 'queue', 'replay', 'submission')),
                                              name='incident_audit_source'),
        ),
        migrations.RunPython(copy_file_incidents, verify_rollback),
    ]
