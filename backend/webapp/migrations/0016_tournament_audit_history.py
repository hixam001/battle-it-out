# SPDX-License-Identifier: AGPL-3.0-only
from django.db import migrations, models


# Lock out legacy writers between reading the snapshot and clearing the copied array.
MOVE_AUDIT = """
LOCK TABLE webapp_tournamentstate IN ACCESS EXCLUSIVE MODE;
INSERT INTO webapp_tournamentauditevent (sequence, data)
SELECT position - 1, event
FROM webapp_tournamentstate
CROSS JOIN LATERAL jsonb_array_elements(metadata -> 'audit') WITH ORDINALITY AS history(event, position)
WHERE id = 1;
UPDATE webapp_tournamentstate SET metadata = jsonb_set(metadata, '{audit}', '[]') WHERE id = 1;
"""

RESTORE_AUDIT = """
LOCK TABLE webapp_tournamentstate IN ACCESS EXCLUSIVE MODE;
UPDATE webapp_tournamentstate
SET metadata = jsonb_set(metadata, '{audit}', (
    SELECT COALESCE(jsonb_agg(data ORDER BY sequence), '[]') FROM webapp_tournamentauditevent
))
WHERE id = 1;
"""


class Migration(migrations.Migration):
    dependencies = [('webapp', '0015_retained_audit')]

    operations = [
        migrations.CreateModel(
            name='TournamentAuditEvent',
            fields=[
                ('sequence', models.PositiveBigIntegerField(primary_key=True, serialize=False)),
                ('data', models.JSONField()),
            ],
        ),
        migrations.RunSQL(MOVE_AUDIT, RESTORE_AUDIT),
        migrations.AddConstraint(
            model_name='tournamentstate',
            constraint=models.CheckConstraint(condition=models.Q(metadata__audit=[]),
                                              name='tournament_audit_has_empty_marker'),
        ),
        migrations.RunSQL(
            '''CREATE TRIGGER immutable_history BEFORE UPDATE OR DELETE ON webapp_tournamentauditevent
               FOR EACH ROW EXECUTE FUNCTION bio_reject_history_change()''',
            'DROP TRIGGER immutable_history ON webapp_tournamentauditevent',
        ),
    ]
