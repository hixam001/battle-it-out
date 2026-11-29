# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('webapp', '0005_work_queue_store'),
    ]

    operations = [
        migrations.CreateModel(
            name='TournamentState',
            fields=[
                ('id', models.SmallIntegerField(primary_key=True, serialize=False)),
                ('metadata', models.JSONField()),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(condition=models.Q(id=1), name='single_tournament_state'),
                    models.CheckConstraint(
                        condition=models.Q(metadata__has_keys=('schema', 'audit'), metadata__schema=1),
                        name='tournament_state_schema',
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name='TournamentStoreRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('section', models.CharField(max_length=16)),
                ('record_key', models.CharField(max_length=257)),
                ('data', models.JSONField()),
                ('state', models.ForeignKey(
                    db_index=False, on_delete=django.db.models.deletion.PROTECT, to='webapp.tournamentstate',
                )),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(
                        condition=models.Q(section__in=('tournaments', 'idempotency', 'notice_receipts')),
                        name='tournament_store_record_section',
                    ),
                    models.UniqueConstraint(fields=('section', 'record_key'), name='one_tournament_store_record'),
                    models.CheckConstraint(
                        condition=~models.Q(section='tournaments') | models.Q(
                            data__has_key='status',
                            data__status__in=(
                                'draft', 'pending_approval', 'rejected', 'approved', 'registration_open',
                                'running', 'completed', 'archived', 'deleted',
                            ),
                        ),
                        name='tournament_store_record_status',
                    ),
                ],
            },
        ),
    ]
