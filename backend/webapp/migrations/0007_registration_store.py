# SPDX-License-Identifier: AGPL-3.0-only

import backend.webapp.fields
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('webapp', '0006_tournament_store'),
    ]

    operations = [
        migrations.CreateModel(
            name='RegistrationState',
            fields=[
                ('id', models.SmallIntegerField(primary_key=True, serialize=False)),
                ('metadata', backend.webapp.fields.LegacyJsonField()),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(condition=models.Q(id=1), name='single_registration_state'),
                ],
            },
        ),
        migrations.CreateModel(
            name='RegistrationStoreRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('section', models.CharField(max_length=11)),
                ('record_key', models.CharField(max_length=40)),
                ('data', backend.webapp.fields.LegacyJsonField()),
                ('state', models.ForeignKey(
                    db_index=False, on_delete=django.db.models.deletion.PROTECT, to='webapp.registrationstate',
                )),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(
                        condition=models.Q(section__in=('tournaments',)),
                        name='registration_store_record_section',
                    ),
                    models.UniqueConstraint(fields=('section', 'record_key'), name='one_registration_store_record'),
                ],
            },
        ),
    ]
