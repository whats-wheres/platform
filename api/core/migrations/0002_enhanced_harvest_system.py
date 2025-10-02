# Enhanced Harvest System for Phase 1.3: Core Models
# Adds bulk processing tracking and performance monitoring to HarvestJob

from django.db import migrations, models
import uuid


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        # Enhance HarvestJob model for scale
        migrations.AddField(
            model_name='harvestjob',
            name='batch_size',
            field=models.IntegerField(default=1000, help_text='Number of records per batch'),
        ),
        
        migrations.AddField(
            model_name='harvestjob',
            name='total_records_found',
            field=models.IntegerField(default=0, help_text='Total records discovered'),
        ),
        
        migrations.AddField(
            model_name='harvestjob',
            name='current_batch',
            field=models.IntegerField(default=0, help_text='Current batch being processed'),
        ),
        
        migrations.AddField(
            model_name='harvestjob',
            name='total_batches',
            field=models.IntegerField(default=0, help_text='Total batches to process'),
        ),
        
        migrations.AddField(
            model_name='harvestjob',
            name='records_skipped',
            field=models.IntegerField(default=0, help_text='Records skipped (duplicates, invalid, etc.)'),
        ),
        
        migrations.AddField(
            model_name='harvestjob',
            name='records_failed',
            field=models.IntegerField(default=0, help_text='Records that failed to process'),
        ),
        
        migrations.AddField(
            model_name='harvestjob',
            name='progress_percentage',
            field=models.FloatField(default=0.0, help_text='Progress percentage (0-100)'),
        ),
        
        migrations.AddField(
            model_name='harvestjob',
            name='processing_rate_per_second',
            field=models.FloatField(null=True, blank=True, help_text='Records processed per second'),
        ),
        
        migrations.AddField(
            model_name='harvestjob',
            name='estimated_completion',
            field=models.DateTimeField(null=True, blank=True, help_text='Estimated completion time'),
        ),
        
        migrations.AddField(
            model_name='harvestjob',
            name='memory_usage_mb',
            field=models.FloatField(null=True, blank=True, help_text='Peak memory usage in MB'),
        ),
        
        migrations.AddField(
            model_name='harvestjob',
            name='harvest_config',
            field=models.JSONField(default=dict, blank=True, help_text='Harvester configuration parameters'),
        ),
        
        migrations.AddField(
            model_name='harvestjob',
            name='performance_metrics',
            field=models.JSONField(default=dict, blank=True, help_text='Performance metrics and timing data'),
        ),
        
        # Create HarvestJobLog for detailed tracking
        migrations.CreateModel(
            name='HarvestJobLog',
            fields=[
                ('id', models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)),
                ('harvest_job', models.ForeignKey('core.HarvestJob', on_delete=models.CASCADE, related_name='logs')),
                ('timestamp', models.DateTimeField(auto_now_add=True)),
                ('level', models.CharField(max_length=10, choices=[
                    ('DEBUG', 'Debug'),
                    ('INFO', 'Info'), 
                    ('WARNING', 'Warning'),
                    ('ERROR', 'Error'),
                    ('CRITICAL', 'Critical')
                ])),
                ('message', models.TextField()),
                ('batch_number', models.IntegerField(null=True, blank=True)),
                ('record_id', models.CharField(max_length=255, blank=True)),
                ('extra_data', models.JSONField(default=dict, blank=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'db_table': 'core_harvestjoblog',
                'verbose_name': 'Harvest Job Log',
                'verbose_name_plural': 'Harvest Job Logs',
                'indexes': [
                    models.Index(fields=['harvest_job', 'timestamp'], name='log_job_time_idx'),
                    models.Index(fields=['level', 'timestamp'], name='log_level_time_idx'),
                    models.Index(fields=['batch_number'], name='log_batch_idx'),
                ],
            },
        ),
        
        # Create HarvestMetrics for performance tracking
        migrations.CreateModel(
            name='HarvestMetrics',
            fields=[
                ('id', models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)),
                ('data_source', models.ForeignKey('core.DataSource', on_delete=models.CASCADE, related_name='metrics')),
                ('date', models.DateField(auto_now_add=True)),
                ('total_records_processed', models.IntegerField(default=0)),
                ('total_records_created', models.IntegerField(default=0)),
                ('total_records_updated', models.IntegerField(default=0)),
                ('total_records_failed', models.IntegerField(default=0)),
                ('average_processing_time_seconds', models.FloatField(default=0.0)),
                ('peak_memory_usage_mb', models.FloatField(default=0.0)),
                ('total_processing_time_seconds', models.FloatField(default=0.0)),
                ('success_rate_percentage', models.FloatField(default=0.0)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'db_table': 'core_harvestmetrics',
                'verbose_name': 'Harvest Metrics',
                'verbose_name_plural': 'Harvest Metrics',
                'unique_together': [('data_source', 'date')],
                'indexes': [
                    models.Index(fields=['data_source', 'date'], name='metrics_source_date_idx'),
                    models.Index(fields=['date'], name='metrics_date_idx'),
                ],
            },
        ),
    ]