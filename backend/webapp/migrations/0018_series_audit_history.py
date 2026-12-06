# SPDX-License-Identifier: AGPL-3.0-only
from django.db import migrations, models

from backend.webapp.fields import LegacyJsonField


def series_models(apps, schema_editor):
    schema_editor.execute('LOCK TABLE webapp_matchorchestrationstate IN ACCESS EXCLUSIVE MODE')
    alias = schema_editor.connection.alias
    records = apps.get_model('webapp', 'MatchOrchestrationRecord').objects.using(alias)
    events = apps.get_model('webapp', 'SeriesAuditEvent').objects.using(alias)
    return records.filter(section='series'), events


def move_history(apps, schema_editor):
    records, events = series_models(apps, schema_editor)
    for record in records.iterator(chunk_size=200):
        if 'history' not in record.data:
            continue
        events.bulk_create([
            events.model(series_id=record.record_key, sequence=sequence, data=event)
            for sequence, event in enumerate(record.data['history'])
        ], batch_size=1000)
        record.data['history'] = None
        record.save(update_fields=['data'], using=schema_editor.connection.alias)


def restore_history(apps, schema_editor):
    records, events = series_models(apps, schema_editor)
    if events.exclude(series_id__in=records.values('record_key')).exists():
        raise RuntimeError('Migration rollback would discard retained audit for deleted series.')
    for record in records.iterator(chunk_size=200):
        if 'history' not in record.data:
            continue
        record.data['history'] = list(events.filter(series_id=record.record_key).order_by('sequence')
                                      .values_list('data', flat=True))
        record.save(update_fields=['data'], using=schema_editor.connection.alias)


class Migration(migrations.Migration):
    dependencies = [('webapp', '0017_library_audit_history')]

    operations = [
        migrations.CreateModel(
            name='SeriesAuditEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('series_id', models.CharField(max_length=128)),
                ('sequence', models.PositiveBigIntegerField()),
                ('data', LegacyJsonField()),
            ],
            options={'constraints': [
                models.UniqueConstraint(fields=('series_id', 'sequence'), name='one_series_audit_event'),
            ]},
        ),
        migrations.RunPython(move_history, restore_history),
        migrations.RunSQL(
            '''CREATE TRIGGER immutable_history BEFORE UPDATE OR DELETE ON webapp_seriesauditevent
               FOR EACH ROW EXECUTE FUNCTION bio_reject_history_change()''',
            'DROP TRIGGER immutable_history ON webapp_seriesauditevent',
        ),
    ]
