# Generated consolidated migration for datasets app
# Consolidates all migrations 0001-0027 into a single comprehensive migration

import uuid
import logging
from django.db import migrations, models
import django.contrib.gis.db.models.fields
import django.contrib.postgres.fields
import django.db.models.deletion


logger = logging.getLogger(__name__)


def populate_missing_spatial_data(apps, schema_editor):
    """
    Populate spatial data (geometry field) from bounding box coordinates
    for datasets that have bbox but no geometry.
    """
    Dataset = apps.get_model('datasets', 'Dataset')
    
    datasets_with_bbox = Dataset.objects.filter(
        bbox_west__isnull=False,
        bbox_south__isnull=False, 
        bbox_east__isnull=False,
        bbox_north__isnull=False,
        geometry__isnull=True
    )
    
    logger.info(f"Found {datasets_with_bbox.count()} datasets with bbox but no geometry")
    
    for dataset in datasets_with_bbox:
        try:
            from django.contrib.gis.geos import Polygon
            
            # Create polygon from bounding box
            bbox_polygon = Polygon.from_bbox([
                dataset.bbox_west,
                dataset.bbox_south,
                dataset.bbox_east,
                dataset.bbox_north
            ])
            
            dataset.geometry = bbox_polygon
            dataset.save(update_fields=['geometry'])
            
        except Exception as e:
            logger.warning(f"Could not create geometry for dataset {dataset.id}: {e}")


def reverse_populate_spatial_data(apps, schema_editor):
    """Reverse operation for populate_missing_spatial_data"""
    pass  # We don't want to remove geometry data on reverse


def populate_globalgazetteer_data(apps, schema_editor):
    """Populate initial UK gazetteer data with global extensions"""
    GlobalGazetteer = apps.get_model('datasets', 'GlobalGazetteer')
    
    # Check if data already exists
    if GlobalGazetteer.objects.exists():
        logger.info("GlobalGazetteer data already exists, skipping population")
        return
    
    # Import basic UK data
    initial_data = [
        # Major UK cities with global context
        {
            'name': 'London', 'name_lower': 'london',
            'display_name': 'London, Greater London, England, United Kingdom',
            'place_type': 'city', 'place_class': 'place',
            'lon': -0.1278, 'lat': 51.5074,
            'country_code': 'GB', 'country_name': 'United Kingdom',
            'region': 'England', 'county': 'Greater London',
            'importance': 0.9, 'confidence_score': 0.95,
            'search_tier': 1, 'buffer_km': 30.0
        },
        {
            'name': 'Manchester', 'name_lower': 'manchester', 
            'display_name': 'Manchester, Greater Manchester, England, United Kingdom',
            'place_type': 'city', 'place_class': 'place',
            'lon': -2.2426, 'lat': 53.4808,
            'country_code': 'GB', 'country_name': 'United Kingdom',
            'region': 'England', 'county': 'Greater Manchester',
            'importance': 0.8, 'confidence_score': 0.9,
            'search_tier': 1, 'buffer_km': 25.0
        },
        {
            'name': 'Birmingham', 'name_lower': 'birmingham',
            'display_name': 'Birmingham, West Midlands, England, United Kingdom', 
            'place_type': 'city', 'place_class': 'place',
            'lon': -1.8904, 'lat': 52.4862,
            'country_code': 'GB', 'country_name': 'United Kingdom',
            'region': 'England', 'county': 'West Midlands',
            'importance': 0.8, 'confidence_score': 0.9,
            'search_tier': 1, 'buffer_km': 25.0
        },
        {
            'name': 'Glasgow', 'name_lower': 'glasgow',
            'display_name': 'Glasgow, Scotland, United Kingdom',
            'place_type': 'city', 'place_class': 'place', 
            'lon': -4.2518, 'lat': 55.8642,
            'country_code': 'GB', 'country_name': 'United Kingdom',
            'region': 'Scotland', 'county': '',
            'importance': 0.8, 'confidence_score': 0.9,
            'search_tier': 1, 'buffer_km': 25.0
        },
        {
            'name': 'Edinburgh', 'name_lower': 'edinburgh',
            'display_name': 'Edinburgh, Scotland, United Kingdom',
            'place_type': 'city', 'place_class': 'place',
            'lon': -3.1883, 'lat': 55.9533,
            'country_code': 'GB', 'country_name': 'United Kingdom', 
            'region': 'Scotland', 'county': '',
            'importance': 0.8, 'confidence_score': 0.9,
            'search_tier': 1, 'buffer_km': 20.0
        },
        {
            'name': 'Cardiff', 'name_lower': 'cardiff',
            'display_name': 'Cardiff, Wales, United Kingdom',
            'place_type': 'city', 'place_class': 'place',
            'lon': -3.1791, 'lat': 51.4816,
            'country_code': 'GB', 'country_name': 'United Kingdom',
            'region': 'Wales', 'county': '',
            'importance': 0.7, 'confidence_score': 0.9,
            'search_tier': 1, 'buffer_km': 20.0
        },
        {
            'name': 'Belfast', 'name_lower': 'belfast',
            'display_name': 'Belfast, Northern Ireland, United Kingdom',
            'place_type': 'city', 'place_class': 'place',
            'lon': -5.9301, 'lat': 54.5973,
            'country_code': 'GB', 'country_name': 'United Kingdom',
            'region': 'Northern Ireland', 'county': '',
            'importance': 0.7, 'confidence_score': 0.9,
            'search_tier': 1, 'buffer_km': 20.0
        },
        # Countries/Regions
        {
            'name': 'England', 'name_lower': 'england',
            'display_name': 'England, United Kingdom',
            'place_type': 'country', 'place_class': 'place',
            'lon': -1.4746, 'lat': 52.3555,
            'country_code': 'GB', 'country_name': 'United Kingdom',
            'region': 'England', 'county': '',
            'importance': 0.95, 'confidence_score': 0.95,
            'search_tier': 1, 'buffer_km': 100.0
        },
        {
            'name': 'Scotland', 'name_lower': 'scotland', 
            'display_name': 'Scotland, United Kingdom',
            'place_type': 'country', 'place_class': 'place',
            'lon': -4.2026, 'lat': 56.4907,
            'country_code': 'GB', 'country_name': 'United Kingdom',
            'region': 'Scotland', 'county': '',
            'importance': 0.95, 'confidence_score': 0.95,
            'search_tier': 1, 'buffer_km': 150.0
        },
        {
            'name': 'Wales', 'name_lower': 'wales',
            'display_name': 'Wales, United Kingdom',
            'place_type': 'country', 'place_class': 'place',
            'lon': -3.7837, 'lat': 52.1307,
            'country_code': 'GB', 'country_name': 'United Kingdom',
            'region': 'Wales', 'county': '',
            'importance': 0.95, 'confidence_score': 0.95,
            'search_tier': 1, 'buffer_km': 75.0
        },
        {
            'name': 'United Kingdom', 'name_lower': 'united kingdom',
            'display_name': 'United Kingdom',
            'place_type': 'country', 'place_class': 'place',
            'lon': -3.4360, 'lat': 55.3781,
            'country_code': 'GB', 'country_name': 'United Kingdom',
            'region': 'United Kingdom', 'county': '',
            'importance': 1.0, 'confidence_score': 1.0,
            'search_tier': 1, 'buffer_km': 200.0
        }
    ]
    
    from django.contrib.gis.geos import Point
    from django.utils import timezone
    
    for data in initial_data:
        try:
            coordinates = Point(data['lon'], data['lat'], srid=4326)
            
            GlobalGazetteer.objects.create(
                name=data['name'],
                name_lower=data['name_lower'],
                display_name=data['display_name'],
                place_type=data['place_type'],
                place_class=data['place_class'],
                coordinates=coordinates,
                country_code=data['country_code'],
                country_name=data['country_name'],
                region=data['region'],
                county=data['county'],
                importance=data['importance'],
                confidence_score=data['confidence_score'],
                search_tier=data['search_tier'],
                buffer_km=data['buffer_km'],
                is_active=True,
                created_at=timezone.now(),
                updated_at=timezone.now()
            )
        except Exception as e:
            logger.warning(f"Could not create gazetteer entry for {data['name']}: {e}")
    
    logger.info(f"Populated {len(initial_data)} initial GlobalGazetteer entries")


def reverse_populate_globalgazetteer_data(apps, schema_editor):
    """Remove initial gazetteer data"""
    GlobalGazetteer = apps.get_model('datasets', 'GlobalGazetteer')
    GlobalGazetteer.objects.all().delete()


class Migration(migrations.Migration):
    """
    Complete Consolidated Schema Migration for Datasets App
    
    This migration consolidates all migrations 0001-0027 into a single comprehensive schema.
    It creates the complete database structure for the GIS data platform including:
    - Dataset model with full metadata fields
    - GlobalGazetteer model for worldwide location searches  
    - OS (Ordnance Survey) integration models
    - Monitoring and performance tracking models
    - Complete spatial indexes and constraints
    - Database views for optimized queries
    
    Safe for production: Yes (consolidated from tested migrations)
    Reversible: Yes (with data loss warnings)
    Data loss risk: None for new installs
    
    Replaces migrations: 0001-0027 (all existing migrations)
    Performance impact: Medium (creates spatial indexes and views)
    Dependencies: core.0001_initial
    """

    replaces = [
        ('datasets', '0001_add_enhanced_metadata_fields'),
        ('datasets', '0001_consolidated_initial_schema'),
        ('datasets', '0002_initial'),
        ('datasets', '0003_enhance_metadata_schema'),
        ('datasets', '0004_populate_spatial_data'),
        ('datasets', '0005_add_spatial_indexes'),
        ('datasets', '0006_enhanced_spatial_indexes'),
        ('datasets', '0007_uk_gazetteer_cache'),
        ('datasets', '0008_enhanced_harvest_system'),
        ('datasets', '0009_fix_vector_type_null_constraint'),
        ('datasets', '0010_alter_ukgazetteer_id_alter_ukgazetteer_place_type'),
        ('datasets', '0011_dataset_api_docs_url'),
        ('datasets', '0012_osdatapackage_osdownloadrequest_osdatapackageversion_and_more'),
        ('datasets', '0013_dataset_os_product_category'),
        ('datasets', '0014_rename_stac_to_ogc'),
        ('datasets', '0015_datasetviewhistory'),
        ('datasets', '0016_fix_british_english_spellings'),
        ('datasets', '0017_remove_dataset_datasets_da_contact_07b7e5_idx_and_more'),
        ('datasets', '0018_5_add_feature_fields'),
        ('datasets', '0018_global_gazetteer_extension'),
        ('datasets', '0019_5_add_trigram_extension'),
        ('datasets', '0019_make_global_fields_nullable'),
        ('datasets', '0020_globalgazetteer_full_optimization'),
        ('datasets', '0021_add_monitoring_tables'),
        ('datasets', '0022_add_alternate_names_text_field'),
        ('datasets', '0023_add_unique_constraint_external_source'),
        ('datasets', '0023_merge_20250828_1611'),
        ('datasets', '0024_add_countries_covered'),
        ('datasets', '0025_rename_ukgazetteer_to_globalgazetteer'),
        ('datasets', '0026_merge_20250901_1657'),
        ('datasets', '0027_adminboundariesview_majorcitiesview_and_more'),
    ]

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        # Enable required extensions
        migrations.RunSQL(
            sql='CREATE EXTENSION IF NOT EXISTS pg_trgm;',
            reverse_sql='-- Extension pg_trgm will remain',
        ),
        
        # Create core Dataset model with all fields
        migrations.CreateModel(
            name='Dataset',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('title', models.CharField(max_length=500)),
                ('description', models.TextField()),
                ('keywords', django.contrib.postgres.fields.ArrayField(base_field=models.CharField(max_length=100), blank=True, default=list, size=None)),
                ('data_type', models.CharField(choices=[('vector', 'Vector Data'), ('raster', 'Raster Data'), ('timeseries', 'Time Series'), ('3d', '3D Data'), ('tabular', 'Tabular Data'), ('other', 'Other')], default='other', max_length=20)),
                ('vector_type', models.CharField(blank=True, null=True, choices=[('points', 'Points/Markers'), ('lines', 'Lines/Polylines'), ('polygons', 'Polygons/Areas'), ('multigeometry', 'Mixed Geometry')], max_length=20)),
                ('feature_types', django.contrib.postgres.fields.ArrayField(base_field=models.CharField(max_length=100), blank=True, default=list, size=None)),
                ('external_id', models.CharField(max_length=255)),
                ('source_url', models.URLField(blank=True)),
                ('access_methods', django.contrib.postgres.fields.ArrayField(base_field=models.CharField(choices=[('download', 'Direct Download'), ('api', 'REST API'), ('wms', 'Web Map Service'), ('wfs', 'Web Feature Service'), ('wmts', 'Web Map Tile Service'), ('ogc', 'OGC API'), ('other', 'Other Method')], max_length=20), blank=True, default=list, size=None)),
                ('licensing', models.CharField(choices=[('open', 'Open Data'), ('commercial', 'Commercial Licence'), ('restricted', 'Restricted Use'), ('unknown', 'Unknown')], default='unknown', max_length=20)),
                ('licence_url', models.URLField(blank=True)),
                ('temporal_start', models.DateTimeField(blank=True, null=True)),
                ('temporal_end', models.DateTimeField(blank=True, null=True)),
                ('update_frequency', models.CharField(blank=True, max_length=100)),
                ('last_updated', models.DateTimeField(blank=True, null=True)),
                ('bbox_north', models.FloatField(blank=True, null=True)),
                ('bbox_south', models.FloatField(blank=True, null=True)),
                ('bbox_east', models.FloatField(blank=True, null=True)),
                ('bbox_west', models.FloatField(blank=True, null=True)),
                ('geometry', django.contrib.gis.db.models.fields.GeometryField(blank=True, null=True, srid=4326)),
                ('formats_available', django.contrib.postgres.fields.ArrayField(base_field=models.CharField(max_length=50), blank=True, default=list, size=None)),
                ('coordinate_system', models.CharField(blank=True, max_length=50)),
                ('resolution_metres', models.FloatField(blank=True, null=True)),
                ('scale_denominator', models.IntegerField(blank=True, null=True)),
                ('accuracy_metres', models.FloatField(blank=True, null=True)),
                ('estimated_file_size', models.BigIntegerField(blank=True, null=True)),
                ('preview_wms_url', models.URLField(blank=True)),
                ('thumbnail_url', models.URLField(blank=True)),
                ('quality_score', models.FloatField(blank=True, null=True)),
                ('download_count', models.IntegerField(default=0)),
                ('view_count', models.IntegerField(default=0)),
                ('ogc_metadata', models.JSONField(blank=True, default=dict)),
                ('is_public', models.BooleanField(default=True)),
                ('is_available', models.BooleanField(default=True)),
                ('harvest_status', models.CharField(default='active', max_length=20)),
                
                # Enhanced metadata fields
                ('access_constraints', models.TextField(blank=True, help_text='Access restrictions')),
                ('collection_id', models.CharField(blank=True, help_text='Parent collection identifier', max_length=255)),
                ('contact_email', models.EmailField(blank=True, max_length=254)),
                ('contact_organisation', models.CharField(blank=True, max_length=255)),
                ('contact_role', models.CharField(blank=True, help_text='pointOfContact, owner, distributor, etc.', max_length=50)),
                ('inspire_themes', django.contrib.postgres.fields.ArrayField(base_field=models.CharField(max_length=100), blank=True, default=list, help_text='INSPIRE theme categories', size=None)),
                ('instruments', django.contrib.postgres.fields.ArrayField(base_field=models.CharField(max_length=100), blank=True, default=list, help_text='Instruments used for data collection', size=None)),
                ('last_metadata_update', models.DateTimeField(auto_now=True)),
                ('lineage_statement', models.TextField(blank=True, help_text='Data processing history and lineage')),
                ('metadata_completeness_score', models.FloatField(blank=True, help_text='Automated metadata completeness score (0-100)', null=True)),
                ('other_constraints', models.TextField(blank=True, help_text='Other limitations or constraints')),
                ('platform', models.CharField(blank=True, help_text='Acquisition platform (satellite, aircraft, ground)', max_length=100)),
                ('processing_level', models.CharField(blank=True, help_text='Processing level (L0, L1A, L1B, L2, etc.)', max_length=50)),
                ('purpose', models.TextField(blank=True, help_text='Purpose for which the dataset was created')),
                ('search_vector', models.TextField(blank=True, help_text='Computed field for full-text search')),
                ('semantic_tags', django.contrib.postgres.fields.ArrayField(base_field=models.CharField(max_length=50), blank=True, default=list, help_text='Machine-readable semantic tags', size=None)),
                ('spatial_representation_type', models.CharField(blank=True, help_text='Vector, grid, textTable, etc.', max_length=50)),
                ('themes', django.contrib.postgres.fields.ArrayField(base_field=models.CharField(max_length=100), blank=True, default=list, help_text='Semantic themes (INSPIRE, domain-specific)', size=None)),
                ('topic_categories', django.contrib.postgres.fields.ArrayField(base_field=models.CharField(choices=[('boundaries', 'Administrative Boundaries'), ('climatologyMeteorologyAtmosphere', 'Climate, Meteorology, Atmosphere'), ('economy', 'Economy'), ('elevation', 'Elevation'), ('environment', 'Environment'), ('geoscientificInformation', 'Geoscientific Information'), ('health', 'Health'), ('imageryBaseMapsEarthCover', 'Imagery, Base Maps, Earth Cover'), ('intelligenceMilitary', 'Intelligence, Military'), ('inlandWaters', 'Inland Waters'), ('location', 'Location'), ('oceans', 'Oceans'), ('planningCadastre', 'Planning, Cadastre'), ('society', 'Society'), ('structure', 'Structure'), ('transportation', 'Transportation'), ('utilitiesCommunication', 'Utilities, Communication'), ('biota', 'Biota'), ('farming', 'Farming')], max_length=50), blank=True, default=list, help_text='ISO 19115 topic categories', size=None)),
                ('use_limitations', models.TextField(blank=True, help_text='Legal constraints on dataset usage')),
                
                # Additional fields from later migrations
                ('api_docs_url', models.URLField(blank=True, help_text='URL to API documentation for this dataset')),
                ('os_product_category', models.CharField(blank=True, help_text='OS Product Category', max_length=100)),
                ('feature_class', models.CharField(blank=True, help_text='Feature class from gazetteer', max_length=1)),
                ('feature_code', models.CharField(blank=True, help_text='Feature code from gazetteer', max_length=10)),
                ('alternate_names', models.TextField(blank=True, help_text='Alternative names as text for search')),
                ('countries_covered', django.contrib.postgres.fields.ArrayField(base_field=models.CharField(max_length=3), blank=True, default=list, help_text='List of country codes covered by this dataset', size=None)),
                
                # Foreign key
                ('data_source', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='datasets', to='core.datasource')),
            ],
        ),
        
        # Create GlobalGazetteer model (renamed from UKGazetteer with global extensions)
        migrations.CreateModel(
            name='GlobalGazetteer',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(db_index=True, help_text='Place name', max_length=255)),
                ('name_lower', models.CharField(db_index=True, help_text='Lowercase place name for matching', max_length=255)),
                ('display_name', models.CharField(help_text='Full display name with hierarchy', max_length=500)),
                ('place_type', models.CharField(choices=[
                    ('country', 'Country'), ('region', 'Region'), ('city', 'City'), ('town', 'Town'), 
                    ('village', 'Village'), ('hamlet', 'Hamlet'), ('suburb', 'Suburb'), ('district', 'District'), 
                    ('county', 'County'), ('parish', 'Parish'), ('ward', 'Ward'), ('constituency', 'Constituency'),
                    ('postcode', 'Postcode'), ('postcode_district', 'Postcode District'), ('postcode_sector', 'Postcode Sector'), 
                    ('postcode_unit', 'Postcode Unit'), ('other', 'Other'), ('mountain', 'Mountain'), ('lake', 'Lake'), 
                    ('river', 'River'), ('island', 'Island'), ('valley', 'Valley'), ('forest', 'Forest'), 
                    ('airport', 'Airport'), ('station', 'Station'), ('school', 'School'), ('hospital', 'Hospital'), 
                    ('university', 'University'), ('administrative', 'Administrative'), ('territory', 'Territory'), 
                    ('zone', 'Zone'), ('bay', 'Bay'), ('channel', 'Channel'), ('canal', 'Canal'), ('pass', 'Pass'), 
                    ('volcano', 'Volcano'), ('hill', 'Hill'), ('ridge', 'Ridge'), ('plain', 'Plain'), 
                    ('plateau', 'Plateau'), ('peninsula', 'Peninsula'), ('cape', 'Cape'), ('beach', 'Beach'), 
                    ('cliff', 'Cliff'), ('crater', 'Crater'), ('gorge', 'Gorge'), ('grassland', 'Grassland'), 
                    ('meadow', 'Meadow'), ('vineyard', 'Vineyard'), ('port', 'Port'), ('bridge', 'Bridge'), 
                    ('tunnel', 'Tunnel'), ('dam', 'Dam'), ('cemetery', 'Cemetery'), ('historic', 'Historic'), 
                    ('museum', 'Museum'), ('monument', 'Monument'), ('religious', 'Religious'), ('well', 'Well')
                ], db_index=True, help_text='Type of place', max_length=50)),
                ('place_class', models.CharField(blank=True, help_text='OSM place class', max_length=50)),
                ('coordinates', django.contrib.gis.db.models.fields.PointField(db_index=True, help_text='Point coordinates', srid=4326)),
                ('bbox_west', models.FloatField(blank=True, help_text='Bounding box west', null=True)),
                ('bbox_south', models.FloatField(blank=True, help_text='Bounding box south', null=True)),
                ('bbox_east', models.FloatField(blank=True, help_text='Bounding box east', null=True)),
                ('bbox_north', models.FloatField(blank=True, help_text='Bounding box north', null=True)),
                ('buffer_km', models.FloatField(default=10.0, help_text='Suggested search buffer in km')),
                ('importance', models.FloatField(default=0.5, help_text='Importance score (0-1)')),
                ('population', models.IntegerField(blank=True, help_text='Population if known', null=True)),
                ('postcode_area', models.CharField(blank=True, db_index=True, help_text='Postcode area (e.g., SW, M, ME)', max_length=4)),
                ('admin_level', models.IntegerField(blank=True, help_text='Administrative level', null=True)),
                ('region', models.CharField(blank=True, db_index=True, help_text='Region/country (England, Scotland, Wales, NI)', max_length=100)),
                ('county', models.CharField(blank=True, db_index=True, help_text='County or equivalent', max_length=100)),
                ('local_authority', models.CharField(blank=True, help_text='Local authority', max_length=100)),
                ('geohash', models.CharField(blank=True, db_index=True, help_text='Geohash for spatial clustering', max_length=12)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('last_verified', models.DateTimeField(blank=True, help_text='Last time coordinates were verified', null=True)),
                ('is_active', models.BooleanField(db_index=True, default=True, help_text='Whether this entry is active')),
                
                # Global gazetteer extensions
                ('country_code', models.CharField(blank=True, db_index=True, help_text='ISO country code (e.g., GB, US, FR)', max_length=3, null=True)),
                ('country_name', models.CharField(blank=True, db_index=True, help_text='Full country name', max_length=100, null=True)),
                ('admin_level_1', models.CharField(blank=True, db_index=True, help_text='First-level administrative division', max_length=100, null=True)),
                ('admin_level_2', models.CharField(blank=True, db_index=True, help_text='Second-level administrative division', max_length=100, null=True)),
                ('admin_level_3', models.CharField(blank=True, db_index=True, help_text='Third-level administrative division', max_length=100, null=True)),
                ('country', models.CharField(max_length=50, default='United Kingdom', db_index=True)),
                ('data_source', models.ForeignKey('core.DataSource', on_delete=models.SET_NULL, null=True, blank=True, related_name='gazetteer_entries', help_text='Source of this gazetteer entry')),
                ('external_id', models.CharField(blank=True, db_index=True, help_text='External identifier from source', max_length=255, null=True)),
                ('confidence_score', models.FloatField(blank=True, help_text='Confidence in location accuracy (0-1)', null=True)),
                ('feature_class', models.CharField(blank=True, db_index=True, help_text='Feature class (A=Admin, P=Populated, etc.)', max_length=1, null=True)),
                ('feature_code', models.CharField(blank=True, db_index=True, help_text='Feature code (ADM1, PPL, etc.)', max_length=10, null=True)),
                ('search_tier', models.IntegerField(default=3, db_index=True, help_text='Search priority tier (1=highest)')),
                ('elevation', models.IntegerField(null=True, blank=True, help_text='Elevation in meters')),
                ('timezone', models.CharField(max_length=50, blank=True, help_text='Timezone identifier')),
                ('modification_date', models.DateField(null=True, blank=True, help_text='Global gazetteer last modification date')),
                ('alternate_names', models.JSONField(default=list, blank=True, help_text='Alternative place names in different languages')),
                ('language_codes', models.JSONField(default=list, blank=True, help_text='ISO language codes for alternate names')),
                ('alternate_names_text', models.TextField(blank=True, help_text='Flattened alternate names for efficient text search')),
            ],
            options={
                'db_table': 'datasets_globalgazetteer',
                'verbose_name': 'Global Gazetteer Entry',
                'verbose_name_plural': 'Global Gazetteer Entries',
            },
        ),
        
        # OS (Ordnance Survey) integration models
        migrations.CreateModel(
            name='OSDataPackage',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('os_package_id', models.CharField(help_text='OS Data Package ID from API', max_length=50, unique=True)),
                ('name', models.CharField(help_text='Package name from OS', max_length=255)),
                ('product_id', models.CharField(help_text='OS Product ID', max_length=50)),
                ('product_name', models.CharField(help_text='OS Product name', max_length=255)),
                ('description', models.TextField(blank=True)),
                ('created_on', models.DateField(help_text='Creation date from OS')),
                ('geographic_extent', models.TextField(blank=True, help_text='Description of geographic coverage')),
                ('coverage_area', models.CharField(blank=True, help_text='Coverage area identifier', max_length=255)),
                ('requires_authentication', models.BooleanField(default=True)),
                ('api_key_required', models.BooleanField(default=True)),
                ('oauth_required', models.BooleanField(default=False)),
                ('download_count', models.IntegerField(default=0)),
                ('last_accessed', models.DateTimeField(blank=True, null=True)),
                ('is_active', models.BooleanField(default=True)),
                ('is_available', models.BooleanField(default=True)),
            ],
            options={
                'verbose_name': 'OS Data Package',
                'verbose_name_plural': 'OS Data Packages',
            },
        ),
        
        migrations.CreateModel(
            name='OSDataPackageVersion',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('version_id', models.CharField(help_text='Version identifier from OS', max_length=50)),
                ('version_name', models.CharField(help_text='Version name/number', max_length=100)),
                ('created_on', models.DateField(help_text='Version creation date')),
                ('file_format', models.CharField(help_text='Data format (e.g. GeoPackage, Shapefile)', max_length=50)),
                ('file_size_bytes', models.BigIntegerField(blank=True, help_text='File size in bytes', null=True)),
                ('download_url', models.URLField(help_text='Download URL')),
                ('is_current', models.BooleanField(default=False, help_text='Is this the current version')),
                ('is_available', models.BooleanField(default=True)),
                ('package', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='versions', to='datasets.osdatapackage')),
            ],
            options={
                'unique_together': {('package', 'version_id')},
            },
        ),
        
        migrations.CreateModel(
            name='OSDownloadRequest',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('request_time', models.DateTimeField(auto_now_add=True)),
                ('ip_address', models.GenericIPAddressField()),
                ('user_agent', models.TextField(blank=True)),
                ('download_successful', models.BooleanField(default=False)),
                ('error_message', models.TextField(blank=True)),
                ('file_size_downloaded', models.BigIntegerField(blank=True, null=True)),
                ('download_duration_seconds', models.FloatField(blank=True, null=True)),
                ('package_version', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='download_requests', to='datasets.osdatapackageversion')),
            ],
        ),
        
        # Monitoring and performance models
        migrations.CreateModel(
            name='SearchPerformanceLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('timestamp', models.DateTimeField(auto_now_add=True)),
                ('query', models.CharField(max_length=500)),
                ('country_code', models.CharField(blank=True, max_length=3, null=True)),
                ('results_count', models.IntegerField()),
                ('search_time_ms', models.FloatField()),
                ('search_tier_used', models.IntegerField()),
                ('location_lat', models.FloatField(blank=True, null=True)),
                ('location_lng', models.FloatField(blank=True, null=True)),
                ('user_ip_hash', models.CharField(blank=True, max_length=64, null=True)),
                ('was_successful', models.BooleanField(default=True)),
            ],
        ),
        
        migrations.CreateModel(
            name='PopularSearchTerms',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('query', models.CharField(max_length=500)),
                ('country_code', models.CharField(blank=True, max_length=3, null=True)),
                ('search_count', models.IntegerField(default=1)),
                ('last_searched', models.DateTimeField(auto_now=True)),
                ('first_searched', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'unique_together': {('query', 'country_code')},
            },
        ),
        
        # Dataset-related models
        migrations.CreateModel(
            name='DatasetCollection',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('name', models.CharField(max_length=255)),
                ('description', models.TextField()),
                ('datasets', models.ManyToManyField(blank=True, related_name='collections', to='datasets.dataset')),
            ],
        ),
        
        migrations.CreateModel(
            name='DatasetAsset',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('key', models.CharField(max_length=100)),
                ('title', models.CharField(blank=True, max_length=255)),
                ('description', models.TextField(blank=True)),
                ('href', models.URLField()),
                ('media_type', models.CharField(blank=True, max_length=100)),
                ('file_size', models.BigIntegerField(blank=True, null=True)),
                ('dataset', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='assets', to='datasets.dataset')),
            ],
            options={
                'unique_together': {('dataset', 'key')},
            },
        ),
        
        migrations.CreateModel(
            name='DatasetViewHistory',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('viewed_at', models.DateTimeField(auto_now_add=True)),
                ('ip_address', models.GenericIPAddressField()),
                ('user_agent', models.TextField(blank=True)),
                ('referrer', models.URLField(blank=True)),
                ('dataset', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='view_history', to='datasets.dataset')),
            ],
        ),
        
        # Database views for optimized queries
        migrations.CreateModel(
            name='AdminBoundariesView',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=500)),
                ('name_lower', models.CharField(max_length=500)),
                ('coordinates', django.contrib.gis.db.models.fields.PointField(srid=4326)),
                ('country_code', models.CharField(max_length=3)),
                ('country_name', models.CharField(max_length=100)),
                ('place_type', models.CharField(max_length=50)),
                ('feature_class', models.CharField(max_length=1)),
                ('feature_code', models.CharField(max_length=10)),
                ('admin_level_1', models.CharField(max_length=100)),
                ('admin_level_2', models.CharField(max_length=100)),
                ('importance', models.FloatField()),
                ('confidence_score', models.FloatField()),
            ],
            options={
                'db_table': 'gazetteer_admin_boundaries_view',
                'managed': False,
            },
        ),
        
        migrations.CreateModel(
            name='MajorCitiesView',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=500)),
                ('name_lower', models.CharField(max_length=500)),
                ('coordinates', django.contrib.gis.db.models.fields.PointField(srid=4326)),
                ('country_code', models.CharField(max_length=3)),
                ('country_name', models.CharField(max_length=100)),
                ('place_type', models.CharField(max_length=50)),
                ('population', models.IntegerField()),
                ('importance', models.FloatField()),
                ('confidence_score', models.FloatField()),
                ('feature_class', models.CharField(max_length=1)),
                ('feature_code', models.CharField(max_length=10)),
                ('search_tier', models.IntegerField()),
            ],
            options={
                'db_table': 'gazetteer_major_cities_view',
                'managed': False,
            },
        ),
        
        migrations.CreateModel(
            name='PopularDestinationsView',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=500)),
                ('name_lower', models.CharField(max_length=500)),
                ('coordinates', django.contrib.gis.db.models.fields.PointField(srid=4326)),
                ('country_code', models.CharField(max_length=3)),
                ('country_name', models.CharField(max_length=100)),
                ('place_type', models.CharField(max_length=50)),
                ('population', models.IntegerField()),
                ('importance', models.FloatField()),
                ('confidence_score', models.FloatField()),
                ('feature_class', models.CharField(max_length=1)),
                ('feature_code', models.CharField(max_length=10)),
                ('search_tier', models.IntegerField()),
            ],
            options={
                'db_table': 'gazetteer_popular_destinations_view',
                'managed': False,
            },
        ),
        
        # Add constraints and unique together
        migrations.AlterUniqueTogether(
            name='dataset',
            unique_together={('data_source', 'external_id')},
        ),
        
        # Create all database indexes
        # Dataset indexes
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['title'], name='datasets_da_title_850589_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['data_type'], name='datasets_da_data_ty_f4458b_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['licensing'], name='datasets_da_licensi_b81bc4_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['is_public', 'is_available'], name='datasets_da_is_publ_2e6a3e_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['temporal_start', 'temporal_end'], name='datasets_da_tempora_27f374_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['last_updated'], name='datasets_da_last_up_42572b_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['bbox_north', 'bbox_south', 'bbox_east', 'bbox_west'], name='datasets_da_bbox_no_83abda_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['quality_score'], name='datasets_da_quality_db1040_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['download_count'], name='datasets_da_downloa_82962d_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['harvest_status'], name='datasets_da_harvest_c2295f_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['data_type', 'vector_type'], name='datasets_da_data_ty_07648c_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['licensing', 'is_public'], name='datasets_da_licensi_9e92e1_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['contact_organisation'], name='datasets_da_contact_07b7e5_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['contact_role'], name='datasets_da_contact_0d1589_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['coordinate_system'], name='datasets_da_coordin_b561ff_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['resolution_metres'], name='datasets_da_resolut_7a8338_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['scale_denominator'], name='datasets_da_scale_d_aa868f_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['processing_level'], name='datasets_da_process_e2bf51_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['platform'], name='datasets_da_platfor_79f7b0_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['collection_id'], name='datasets_da_collect_0d2d51_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['data_source', 'collection_id'], name='datasets_da_data_so_30893c_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['metadata_completeness_score'], name='datasets_da_metadat_239999_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['last_metadata_update'], name='datasets_da_last_me_091398_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['quality_score', 'metadata_completeness_score'], name='datasets_da_quality_b8e16f_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['data_type', 'licensing', 'is_public'], name='datasets_da_data_ty_bfeee8_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['data_source', 'harvest_status', 'is_available'], name='datasets_da_data_so_51f8e3_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['temporal_start', 'temporal_end', 'is_public'], name='datasets_da_tempora_81e7fa_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['bbox_west', 'bbox_east', 'bbox_south', 'bbox_north'], name='datasets_da_bbox_we_96bf39_idx'),
        ),
        migrations.AddIndex(
            model_name='dataset',
            index=models.Index(fields=['search_vector'], name='datasets_da_search__9c0d36_idx'),
        ),
        
        # GlobalGazetteer indexes
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['name_lower', 'place_type'], name='globalgazetteer_name_type_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['postcode_area', 'name_lower'], name='globalgazetteer_postcode_name_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['region', 'place_type'], name='globalgazetteer_region_type_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['importance'], name='globalgazetteer_importance_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['geohash'], name='globalgazetteer_geohash_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['country_code', 'name_lower'], name='globalgazetteer_country_name_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['name_lower', 'admin_level_1', 'admin_level_2'], name='globalgazetteer_hierarchical_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['external_id', 'data_source'], name='globalgazetteer_external_source_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['confidence_score'], name='globalgazetteer_confidence_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['search_tier', 'name_lower', 'country_code'], name='globalgaz_tier_name_country_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['feature_class', 'importance', 'population'], name='globalgaz_feat_importance_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['country_code', 'feature_code', 'search_tier'], name='globalgaz_country_feat_tier_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['feature_class'], name='globalgazetteer_feature_class_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['feature_code'], name='globalgazetteer_feature_code_idx'),
        ),
        migrations.AddIndex(
            model_name='globalgazetteer',
            index=models.Index(fields=['search_tier'], name='globalgazetteer_search_tier_idx'),
        ),
        
        # SearchPerformanceLog indexes  
        migrations.AddIndex(
            model_name='searchperformancelog',
            index=models.Index(fields=['timestamp', 'search_tier_used'], name='datasets_se_timesta_94d7e2_idx'),
        ),
        migrations.AddIndex(
            model_name='searchperformancelog',
            index=models.Index(fields=['query', 'country_code'], name='datasets_se_query_2dc3e9_idx'),
        ),
        
        # PopularSearchTerms indexes
        migrations.AddIndex(
            model_name='popularsearchterms',
            index=models.Index(fields=['search_count', 'last_searched'], name='datasets_po_search__a215b2_idx'),
        ),
        migrations.AddIndex(
            model_name='popularsearchterms',
            index=models.Index(fields=['query', 'country_code'], name='datasets_po_query_e5e0d9_idx'),
        ),
        
        # Create spatial and performance indexes with raw SQL
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_geometry_idx ON datasets_dataset USING GIST (geometry);',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_geometry_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_bbox_spatial_idx ON datasets_dataset (bbox_west, bbox_south, bbox_east, bbox_north) WHERE bbox_west IS NOT NULL AND bbox_south IS NOT NULL AND bbox_east IS NOT NULL AND bbox_north IS NOT NULL;',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_bbox_spatial_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_title_lower_idx ON datasets_dataset (LOWER(title));',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_title_lower_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_description_text_idx ON datasets_dataset (description text_pattern_ops);',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_description_text_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_keywords_gin_idx ON datasets_dataset USING GIN (keywords);',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_keywords_gin_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_public_available_idx ON datasets_dataset (created_at DESC, quality_score DESC) WHERE is_public = true AND is_available = true;',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_public_available_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_containment_idx ON datasets_dataset (bbox_west, bbox_east, bbox_south, bbox_north, quality_score DESC) WHERE bbox_west IS NOT NULL AND bbox_south IS NOT NULL AND bbox_east IS NOT NULL AND bbox_north IS NOT NULL AND is_public = true AND is_available = true;',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_containment_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_geometry_spgist_idx ON datasets_dataset USING SPGIST (geometry) WHERE geometry IS NOT NULL AND is_public = true AND is_available = true;',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_geometry_spgist_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_bbox_brin_idx ON datasets_dataset USING BRIN (bbox_west, bbox_south, bbox_east, bbox_north) WITH (pages_per_range = 128) WHERE bbox_west IS NOT NULL AND bbox_south IS NOT NULL AND bbox_east IS NOT NULL AND bbox_north IS NOT NULL;',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_bbox_brin_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_location_lookup_idx ON datasets_dataset (bbox_west, bbox_east, bbox_south, bbox_north, quality_score DESC, created_at DESC) WHERE is_public = true AND is_available = true AND bbox_west IS NOT NULL AND bbox_south IS NOT NULL AND bbox_east IS NOT NULL AND bbox_north IS NOT NULL;',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_location_lookup_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_point_containment_idx ON datasets_dataset (bbox_west, bbox_east, bbox_south, bbox_north) WHERE is_public = true AND is_available = true AND bbox_west IS NOT NULL AND bbox_south IS NOT NULL AND bbox_east IS NOT NULL AND bbox_north IS NOT NULL;',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_point_containment_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_geohash_cluster_idx ON datasets_dataset (data_type, licensing, quality_score DESC) WHERE is_public = true AND is_available = true;',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_geohash_cluster_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS datasets_dataset_faceted_search_idx ON datasets_dataset (data_type, licensing, is_public, is_available, quality_score DESC);',
            reverse_sql='DROP INDEX IF EXISTS datasets_dataset_faceted_search_idx;',
        ),
        
        # GlobalGazetteer spatial indexes
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS globalgazetteer_coordinates_gist_idx ON datasets_globalgazetteer USING GIST (coordinates);',
            reverse_sql='DROP INDEX IF EXISTS globalgazetteer_coordinates_gist_idx;',
        ),
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS globalgazetteer_coordinates_brin_idx ON datasets_globalgazetteer USING BRIN (ST_X(coordinates), ST_Y(coordinates), importance);',
            reverse_sql='DROP INDEX IF EXISTS globalgazetteer_coordinates_brin_idx;',
        ),
        migrations.RunSQL(
            sql="CREATE INDEX IF NOT EXISTS globalgazetteer_fulltext_idx ON datasets_globalgazetteer USING GIN (to_tsvector('english', COALESCE(name, '') || ' ' || COALESCE(display_name, '') || ' ' || COALESCE(region, '') || ' ' || COALESCE(county, '') || ' ' || COALESCE(alternate_names::text, '')));",
            reverse_sql='DROP INDEX IF EXISTS globalgazetteer_fulltext_idx;',
        ),
        
        # Add database constraints
        migrations.RunSQL(
            sql='ALTER TABLE datasets_globalgazetteer ADD CONSTRAINT globalgazetteer_coordinate_bounds_check CHECK (ST_X(coordinates) BETWEEN -180.0 AND 180.0 AND ST_Y(coordinates) BETWEEN -90.0 AND 90.0);',
            reverse_sql='ALTER TABLE datasets_globalgazetteer DROP CONSTRAINT IF EXISTS globalgazetteer_coordinate_bounds_check;',
        ),
        
        # Run data population functions
        migrations.RunPython(
            code=populate_missing_spatial_data,
            reverse_code=reverse_populate_spatial_data,
            hints={'target_db': 'default'},
        ),
        migrations.RunPython(
            code=populate_globalgazetteer_data,
            reverse_code=reverse_populate_globalgazetteer_data,
            hints={'target_db': 'default'},
        ),
        
        # Analyze tables for optimal query planning
        migrations.RunSQL(
            sql='ANALYZE datasets_dataset;',
            reverse_sql='-- No reverse operation needed',
        ),
        migrations.RunSQL(
            sql='ANALYZE datasets_globalgazetteer;',
            reverse_sql='-- No reverse operation needed',
        ),
    ]
