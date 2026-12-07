# SPDX-License-Identifier: AGPL-3.0-only
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('webapp', '0020_submission_file_incident_audit'),
    ]

    operations = [
        migrations.CreateModel(
            name='PendingDisputeNotice',
            fields=[('event', models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE, primary_key=True,
                serialize=False, to='webapp.disputeevent',
            ))],
        ),
    ]
