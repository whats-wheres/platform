# Generated manually for format verification system

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('datasets', '0026_normalize_format_names'),
    ]

    operations = [
        migrations.AddField(
            model_name='datasetendpoint',
            name='verification_status',
            field=models.CharField(
                max_length=20,
                choices=[
                    ('pending', 'Verification Pending'),
                    ('verified', 'Successfully Verified'),
                    ('failed', 'Verification Failed'),
                    ('skipped', 'Verification Skipped'),
                ],
                default='pending',
                help_text='Status of format verification for this endpoint'
            ),
        ),
        migrations.AddField(
            model_name='datasetendpoint',
            name='last_verified',
            field=models.DateTimeField(
                null=True,
                blank=True,
                help_text='Last time this endpoint was verified'
            ),
        ),
        migrations.AddField(
            model_name='datasetendpoint',
            name='verification_error',
            field=models.TextField(
                blank=True,
                help_text='Error message from last verification attempt'
            ),
        ),
        migrations.AddField(
            model_name='datasetendpoint',
            name='verified_formats',
            field=models.JSONField(
                default=list,
                help_text='Formats that were actually verified to be available'
            ),
        ),
        migrations.AddField(
            model_name='datasetendpoint',
            name='verification_response_time_ms',
            field=models.IntegerField(
                null=True,
                blank=True,
                help_text='Response time in milliseconds during verification'
            ),
        ),
        migrations.AddIndex(
            model_name='datasetendpoint',
            index=models.Index(
                fields=['verification_status'],
                name='ds_endpoint_verify_status_idx'
            ),
        ),
        migrations.AddIndex(
            model_name='datasetendpoint',
            index=models.Index(
                fields=['last_verified'],
                name='ds_endpoint_last_verify_idx'
            ),
        ),
    ]