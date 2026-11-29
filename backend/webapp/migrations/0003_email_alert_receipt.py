# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('webapp', '0002_append_only_history'),
    ]

    operations = [
        migrations.CreateModel(
            name='EmailAlertReceipt',
            fields=[
                ('delivery_id', models.CharField(max_length=26, primary_key=True, serialize=False)),
                ('received_at', models.FloatField()),
            ],
            options={
                'constraints': [models.CheckConstraint(
                    condition=models.Q(delivery_id__regex=r'^n-[0-9a-f]{24}$'),
                    name='email_alert_receipt_delivery_id',
                )],
            },
        ),
    ]
