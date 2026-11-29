# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
import django.db.models.fields.json
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('webapp', '0003_email_alert_receipt'),
    ]

    operations = [
        migrations.CreateModel(
            name='WorkQueueState',
            fields=[
                ('id', models.SmallIntegerField(primary_key=True, serialize=False)),
                ('metadata', models.JSONField()),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(condition=models.Q(id=1), name='single_work_queue_state'),
                    models.CheckConstraint(
                        condition=models.Q(metadata__has_keys=('schema', 'seq', 'incidents'), metadata__schema=1),
                        name='work_queue_state_schema',
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name='WorkQueueRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('section', models.CharField(max_length=4)),
                ('record_key', models.CharField(max_length=128)),
                ('data', models.JSONField()),
                ('state', models.ForeignKey(
                    db_index=False, on_delete=django.db.models.deletion.PROTECT, to='webapp.workqueuestate',
                )),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(condition=models.Q(section='jobs'), name='work_queue_record_section'),
                    models.UniqueConstraint(fields=('section', 'record_key'), name='one_work_queue_record'),
                    models.CheckConstraint(
                        condition=models.Q(data__has_keys=('key', 'status'),
                                           data__status__in=('queued', 'running', 'done', 'dead')),
                        name='work_queue_record_status',
                    ),
                    models.UniqueConstraint(
                        django.db.models.fields.json.KeyTextTransform('key', 'data'),
                        condition=models.Q(data__status__in=('queued', 'running')),
                        name='one_live_work_queue_job_key',
                    ),
                ],
            },
        ),
    ]
