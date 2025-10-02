# Generated migration to remove CSW datasets due to poor data quality

from django.db import migrations

def remove_csw_datasets(apps, schema_editor):
    """
    Remove all datasets from CSW data sources due to poor data quality.
    This will cascade delete all related records (coverage, endpoints, etc.)
    """
    DataSource = apps.get_model('core', 'DataSource')
    Dataset = apps.get_model('datasets', 'Dataset')

    # Find CSW data sources
    csw_sources = DataSource.objects.filter(source_type__icontains='CSW')

    if csw_sources.exists():
        print(f"\n=== Removing CSW Data Sources ===")
        for source in csw_sources:
            dataset_count = Dataset.objects.filter(data_source=source).count()
            print(f"Removing {dataset_count} datasets from '{source.name}' ({source.source_type})")

        # Count total datasets to be removed
        total_datasets = Dataset.objects.filter(data_source__in=csw_sources).count()
        print(f"Total datasets to be removed: {total_datasets}")

        # Remove all datasets from CSW sources (CASCADE will handle related records)
        deleted_datasets = Dataset.objects.filter(data_source__in=csw_sources).delete()
        print(f"Deleted: {deleted_datasets}")

        # Remove the CSW data sources themselves
        deleted_sources = csw_sources.delete()
        print(f"Deleted data sources: {deleted_sources}")

        print("=== CSW Data Removal Complete ===\n")
    else:
        print("No CSW data sources found to remove.")

def reverse_remove_csw_datasets(apps, schema_editor):
    """
    This migration cannot be reversed as the data has been permanently deleted.
    You would need to re-run the CSW harvesters to restore the data.
    """
    print("WARNING: This migration cannot be reversed. CSW data has been permanently deleted.")
    print("To restore CSW data, you would need to re-run the CSW harvesters.")

class Migration(migrations.Migration):

    dependencies = [
        ('datasets', '0024_add_missing_fields'),
        ('core', '0004_add_datasource_constraints'),
    ]

    operations = [
        migrations.RunPython(
            remove_csw_datasets,
            reverse_remove_csw_datasets,
            hints={'manage_manually': True}
        ),
    ]