# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('webapp', '0003_email_alert_receipt'),
    ]

    operations = [
        migrations.CreateModel(
            name='NotificationState',
            fields=[
                ('id', models.SmallIntegerField(primary_key=True, serialize=False)),
                ('metadata', models.JSONField()),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(condition=models.Q(id=1), name='single_notification_state'),
                    models.CheckConstraint(
                        condition=models.Q(metadata__has_key='schema', metadata__schema=1),
                        name='notification_state_schema',
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name='NotificationStoreRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('section', models.CharField(max_length=16)),
                ('record_key', models.CharField(max_length=128)),
                ('data', models.JSONField()),
                ('state', models.ForeignKey(
                    db_index=False, on_delete=django.db.models.deletion.PROTECT, to='webapp.notificationstate',
                )),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(
                        condition=models.Q(section__in=('notifications', 'inbox', 'preferences', 'deliveries')),
                        name='notification_store_record_section',
                    ),
                    models.UniqueConstraint(fields=('section', 'record_key'), name='one_notification_store_record'),
                ],
            },
        ),
    ]
