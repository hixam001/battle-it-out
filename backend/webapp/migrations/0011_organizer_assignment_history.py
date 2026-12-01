# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('webapp', '0010_match_orchestration_store'),
    ]

    operations = [
        migrations.CreateModel(
            name='TournamentAccess',
            fields=[
                ('tournament_id', models.CharField(max_length=128, primary_key=True, serialize=False)),
                ('version', models.PositiveIntegerField(default=1)),
            ],
        ),
        migrations.AddField(
            model_name='organizerassignment',
            name='assigned_by',
            field=models.CharField(max_length=128, null=True),
        ),
        migrations.AddField(
            model_name='organizerassignment',
            name='revoked_at',
            field=models.DateTimeField(null=True),
        ),
        migrations.AddField(
            model_name='organizerassignment',
            name='revoked_by',
            field=models.CharField(max_length=128, null=True),
        ),
        migrations.AlterField(
            model_name='organizerassignment',
            name='tournament_id',
            field=models.CharField(db_index=True, max_length=128),
        ),
    ]
