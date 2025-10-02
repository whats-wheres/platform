# Generated manually 2025-01-19

from django.db import migrations, models
from django.contrib.postgres.fields import ArrayField
import logging

logger = logging.getLogger(__name__)


def normalize_format_names_data(apps, schema_editor):
    """Normalize existing format names to human-readable versions"""
    from datasets.utils.format_normalizer import normalize_format_list

    DatasetEndpoint = apps.get_model('datasets', 'DatasetEndpoint')

    # Process in batches to avoid memory issues
    batch_size = 100
    total_updated = 0

    # Get total count for progress tracking
    total_endpoints = DatasetEndpoint.objects.count()
    logger.info(f"Starting format normalization for {total_endpoints} endpoints")

    for offset in range(0, total_endpoints, batch_size):
        endpoints = DatasetEndpoint.objects.all()[offset:offset + batch_size]

        for endpoint in endpoints:
            if endpoint.formats_available:
                # Normalize the format names
                old_formats = endpoint.formats_available
                new_formats = normalize_format_list(old_formats)

                if old_formats != new_formats:
                    endpoint.formats_available = new_formats
                    endpoint.save(update_fields=['formats_available'])
                    total_updated += 1

                    logger.debug(f"Updated endpoint {endpoint.id}: {old_formats} -> {new_formats}")

    logger.info(f"Format normalization complete. Updated {total_updated} endpoints.")


def reverse_normalize_format_names_data(apps, schema_editor):
    """Reverse operation - not implemented as data would be lost"""
    logger.warning("Reverse migration for format names not implemented - manual intervention required")


class Migration(migrations.Migration):

    dependencies = [
        ('datasets', '0025_remove_csw_datasets'),
    ]

    operations = [
        # First increase the field length
        migrations.AlterField(
            model_name='datasetendpoint',
            name='formats_available',
            field=ArrayField(
                models.CharField(max_length=50),
                default=list,
                help_text='Available data formats (e.g., GeoTIFF, Shapefile)'
            ),
        ),

        # Then normalize existing data
        migrations.RunPython(
            normalize_format_names_data,
            reverse_normalize_format_names_data,
        ),
    ]