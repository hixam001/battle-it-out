# SPDX-License-Identifier: AGPL-3.0-only

import backend.webapp.fields
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('webapp', '0009_replay_index_store'),
    ]

    operations = [
        migrations.CreateModel(
            name='MatchOrchestrationState',
            fields=[
                ('id', models.SmallIntegerField(primary_key=True, serialize=False)),
                ('metadata', backend.webapp.fields.LegacyJsonField()),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(condition=models.Q(id=1), name='single_match_orchestration_state'),
                ],
            },
        ),
        migrations.CreateModel(
            name='MatchOrchestrationRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('section', models.CharField(max_length=9)),
                ('record_key', models.CharField(max_length=128)),
                ('data', backend.webapp.fields.LegacyJsonField()),
                ('state', models.ForeignKey(
                    db_index=False, on_delete=django.db.models.deletion.PROTECT, to='webapp.matchorchestrationstate',
                )),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(
                        condition=models.Q(section__in=('matches', 'brackets', 'map_pools', 'series')),
                        name='match_orchestration_record_section',
                    ),
                    models.UniqueConstraint(fields=('section', 'record_key'), name='one_match_orchestration_record'),
                ],
            },
        ),
    ]
