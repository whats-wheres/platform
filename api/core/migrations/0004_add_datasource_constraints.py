# Generated migration for DataSource unique constraints and indexes

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0003_alter_harvestjoblog_id_alter_harvestmetrics_id'),
    ]

    operations = [
        # Add unique constraints for DataSource
        migrations.AddConstraint(
            model_name='datasource',
            constraint=models.UniqueConstraint(
                fields=['name', 'source_type'],
                name='unique_datasource_name_type'
            ),
        ),
        migrations.AddConstraint(
            model_name='datasource',
            constraint=models.UniqueConstraint(
                fields=['base_url', 'source_type'],
                name='unique_datasource_url_type'
            ),
        ),
        
        # Add performance indexes
        migrations.AddIndex(
            model_name='datasource',
            index=models.Index(
                fields=['source_type', 'is_active'],
                name='datasource_type_active_idx'
            ),
        ),
        migrations.AddIndex(
            model_name='datasource',
            index=models.Index(
                fields=['last_harvested'],
                name='datasource_last_harvested_idx'
            ),
        ),
    ]