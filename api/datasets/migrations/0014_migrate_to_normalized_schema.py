# Generated migration for normalized schema data transition
# This migration handles the data transformation from legacy wide table to normalized schema

from django.contrib.gis import geos
from django.contrib.postgres.search import SearchVector
from django.db import migrations, models
from django.db.models import Q
import django.contrib.gis.db.models.fields
import django.contrib.postgres.fields
import logging

logger = logging.getLogger(__name__)


def migrate_to_normalized_schema(apps, schema_editor):
    """
    Migrate data from legacy wide table structure to normalized schema.
    This is the main data migration that transforms the dataset structure.
    """
    # Get the models
    LegacyDataset = apps.get_model('datasets', 'LegacyDataset')
    Dataset = apps.get_model('datasets', 'Dataset')
    DatasetMetadata = apps.get_model('datasets', 'DatasetMetadata')
    DatasetCoverage = apps.get_model('datasets', 'DatasetCoverage')
    DatasetUsage = apps.get_model('datasets', 'DatasetUsage')
    DatasetEndpoint = apps.get_model('datasets', 'DatasetEndpoint')
    Country = apps.get_model('datasets', 'Country')
    DatasetCountry = apps.get_model('datasets', 'DatasetCountry')
    Classification = apps.get_model('datasets', 'Classification')
    DatasetClassification = apps.get_model('datasets', 'DatasetClassification')
    
    # Count original legacy datasets
    original_count = LegacyDataset.objects.count()
    logger.info(f"Starting migration of {original_count} legacy datasets to normalized schema")
    
    migrated_count = 0
    failed_count = 0
    
    # Process datasets in batches for memory efficiency
    batch_size = 1000
    total_batches = (original_count + batch_size - 1) // batch_size
    
    for batch_num in range(total_batches):
        offset = batch_num * batch_size
        
        logger.info(f"Processing batch {batch_num + 1}/{total_batches} (offset: {offset})")
        
        # Get batch of legacy datasets with related data
        datasets = LegacyDataset.objects.select_related().order_by('id')[offset:offset + batch_size]
        
        # Process each dataset in the batch
        for dataset in datasets:
            try:
                # 1. Migrate metadata (most fields stay in the main Dataset model)
                # Update search vector if needed
                if hasattr(dataset, 'title') and hasattr(dataset, 'description'):
                    search_text = f"{dataset.title or ''} {dataset.description or ''}"
                    dataset.search_vector = SearchVector('title', 'description')
                
                dataset.save(update_fields=['search_vector'] if hasattr(dataset, 'search_vector') else [])
                
                # 2. Create or update coverage data if spatial fields exist
                if hasattr(dataset, 'geometry') and dataset.geometry:
                    coverage, created = DatasetCoverage.objects.get_or_create(
                        dataset=dataset,
                        defaults={
                            'geometry': dataset.geometry,
                            'bbox': getattr(dataset, 'bbox', None),
                            'area_sqkm': getattr(dataset, 'area_km2', None),
                        }
                    )
                
                # 3. Create or update usage statistics
                usage, created = DatasetUsage.objects.get_or_create(
                    dataset=dataset,
                    defaults={
                        'view_count': getattr(dataset, 'view_count', 0) or 0,
                        'download_count': getattr(dataset, 'download_count', 0) or 0,
                        'last_accessed': getattr(dataset, 'last_accessed', None),
                        # Note: popularity_score field doesn't exist in normalized schema
                    }
                )
                
                # 4. Create endpoint information if available
                if hasattr(dataset, 'endpoint_url') and dataset.endpoint_url:
                    endpoint, created = DatasetEndpoint.objects.get_or_create(
                        dataset=dataset,
                        defaults={
                            'url': dataset.endpoint_url,
                            'method': getattr(dataset, 'access_method', 'api'),
                            'formats_available': [getattr(dataset, 'format', 'json')] if getattr(dataset, 'format', None) else [],
                            'is_primary': True,
                        }
                    )
                
                # 5. Migrate country relationships
                migrate_country_relationships(dataset, DatasetCountry, Country)
                
                # 6. Migrate classification relationships  
                migrate_classification_relationships(dataset, DatasetClassification, Classification)
                
                migrated_count += 1
                
                if migrated_count % 100 == 0:
                    logger.info(f"Migrated {migrated_count}/{original_count} datasets")
                    
            except Exception as e:
                logger.error(f"Failed to migrate dataset {dataset.id}: {str(e)}")
                failed_count += 1
                continue
    
    # Final validation
    normalized_count = Dataset.objects.count()
    coverage_count = DatasetCoverage.objects.count()
    usage_count = DatasetUsage.objects.count()
    
    logger.info(f"Migration completed:")
    logger.info(f"  - Original datasets: {original_count}")
    logger.info(f"  - Migrated successfully: {migrated_count}")
    logger.info(f"  - Failed migrations: {failed_count}")
    logger.info(f"  - Coverage records created: {coverage_count}")
    logger.info(f"  - Usage records created: {usage_count}")
    
    if migrated_count != original_count:
        raise Exception(f"Migration incomplete: {migrated_count}/{original_count} migrated")


def migrate_country_relationships(dataset, DatasetCountry, Country):
    """Migrate country relationships from ArrayField to normalized M2M."""
    # This assumes the original dataset had a countries ArrayField or ManyToMany
    if hasattr(dataset, 'countries') and dataset.countries.exists():
        for country in dataset.countries.all():
            DatasetCountry.objects.get_or_create(
                dataset=dataset,
                country=country
            )
    
    # Handle array field if it exists
    elif hasattr(dataset, 'country_codes') and dataset.country_codes:
        for country_code in dataset.country_codes:
            try:
                country = Country.objects.get(
                    Q(alpha2=country_code) | Q(alpha_3=country_code)
                )
                DatasetCountry.objects.get_or_create(
                    dataset=dataset,
                    country=country
                )
            except Country.DoesNotExist:
                logger.warning(f"Country not found for code: {country_code}")
            except Country.MultipleObjectsReturned:
                # Use first match
                country = Country.objects.filter(
                    Q(alpha2=country_code) | Q(alpha_3=country_code)
                ).first()
                if country:
                    DatasetCountry.objects.get_or_create(
                        dataset=dataset,
                        country=country
                    )


def migrate_classification_relationships(dataset, DatasetClassification, Classification):
    """Migrate classification relationships to normalized M2M."""
    if hasattr(dataset, 'classifications') and dataset.classifications.exists():
        for classification in dataset.classifications.all():
            DatasetClassification.objects.get_or_create(
                dataset=dataset,
                classification=classification
            )
    
    # Handle classification tags if they exist as array field
    elif hasattr(dataset, 'tags') and dataset.tags:
        for tag in dataset.tags:
            try:
                classification, created = Classification.objects.get_or_create(
                    name=tag,
                    defaults={
                        'description': f'Classification for {tag}',
                        'category': 'general'
                    }
                )
                DatasetClassification.objects.get_or_create(
                    dataset=dataset,
                    classification=classification
                )
            except Exception as e:
                logger.warning(f"Failed to create classification for tag {tag}: {str(e)}")


def calculate_popularity_score(view_count, download_count):
    """Calculate popularity score based on views and downloads."""
    if not view_count:
        return 0
    return float(view_count * 0.7 + (download_count or 0) * 0.3)


def reverse_normalized_migration(apps, schema_editor):
    """
    Reverse the normalized schema migration.
    This is a destructive operation and should be used with caution.
    """
    logger.warning("Reversing normalized schema migration - this will remove normalized data!")
    
    # Get the models
    DatasetMetadata = apps.get_model('datasets', 'DatasetMetadata')
    DatasetCoverage = apps.get_model('datasets', 'DatasetCoverage')
    DatasetUsage = apps.get_model('datasets', 'DatasetUsage')
    DatasetEndpoint = apps.get_model('datasets', 'DatasetEndpoint')
    DatasetCountry = apps.get_model('datasets', 'DatasetCountry')
    DatasetClassification = apps.get_model('datasets', 'DatasetClassification')
    
    # Delete normalized data (this is destructive!)
    logger.info("Deleting normalized schema data...")
    
    counts = {
        'DatasetCountry': DatasetCountry.objects.count(),
        'DatasetClassification': DatasetClassification.objects.count(),
        'DatasetEndpoint': DatasetEndpoint.objects.count(),
        'DatasetUsage': DatasetUsage.objects.count(),
        'DatasetCoverage': DatasetCoverage.objects.count(),
        'DatasetMetadata': DatasetMetadata.objects.count(),
    }
    
    for model_name, count in counts.items():
        logger.info(f"Deleting {count} {model_name} records")
    
    # Delete in reverse dependency order
    DatasetCountry.objects.all().delete()
    DatasetClassification.objects.all().delete()
    DatasetEndpoint.objects.all().delete()
    DatasetUsage.objects.all().delete()
    DatasetCoverage.objects.all().delete()
    DatasetMetadata.objects.all().delete()
    
    logger.info("Normalized schema data removal completed")


class Migration(migrations.Migration):
    """
    Data migration to transform legacy dataset structure to normalized schema.
    
    This migration:
    1. Preserves existing dataset data
    2. Creates normalized relationship tables
    3. Migrates data to the new structure
    4. Maintains referential integrity
    """
    
    atomic = False  # Large data migration, allow partial completion
    
    dependencies = [
        ('datasets', '0013_add_gazetteer_fk_indexes'),
    ]

    operations = [
        # Data migration operation
        migrations.RunPython(
            migrate_to_normalized_schema,
            reverse_normalized_migration,
        ),
        
        # Add indexes for performance after data migration
        migrations.RunSQL(
            sql=(
                "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_coverage_geometry "
                "ON dataset_coverage USING GIST (geometry);"
            ),
            reverse_sql=(
                "DROP INDEX CONCURRENTLY IF EXISTS idx_datasets_coverage_geometry;"
            ),
        ),
        migrations.RunSQL(
            sql=(
                "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_usage_popularity "
                "ON dataset_usage (view_count DESC, download_count DESC);"
            ),
            reverse_sql=(
                "DROP INDEX CONCURRENTLY IF EXISTS idx_datasets_usage_popularity;"
            ),
        ),
        migrations.RunSQL(
            sql=(
                "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_usage_last_accessed "
                "ON dataset_usage (last_accessed DESC);"
            ),
            reverse_sql=(
                "DROP INDEX CONCURRENTLY IF EXISTS idx_datasets_usage_last_accessed;"
            ),
        ),
    ]
