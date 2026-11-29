# SPDX-License-Identifier: AGPL-3.0-only

import backend.webapp.fields
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('webapp', '0008_submission_registry_store'),
    ]

    operations = [
        migrations.CreateModel(
            name='ReplayIndexState',
            fields=[
                ('id', models.SmallIntegerField(primary_key=True, serialize=False)),
                ('metadata', backend.webapp.fields.LegacyJsonField()),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(condition=models.Q(id=1), name='single_replay_index_state'),
                ],
            },
        ),
        migrations.CreateModel(
            name='ReplayIndexRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('section', models.CharField(max_length=11)),
                ('record_key', models.CharField(max_length=128)),
                ('data', backend.webapp.fields.LegacyJsonField()),
                ('state', models.ForeignKey(
                    db_index=False, on_delete=django.db.models.deletion.PROTECT, to='webapp.replayindexstate',
                )),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(
                        condition=models.Q(section__in=('replays', 'tournaments')),
                        name='replay_index_record_section',
                    ),
                    models.UniqueConstraint(fields=('section', 'record_key'), name='one_replay_index_record'),
                ],
            },
        ),
    ]
