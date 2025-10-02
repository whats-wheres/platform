# Generated migration to add external_id fields and fix uniqueness constraints
# for bbox-aware geocoding caching

from django.db import migrations, models
import uuid


class Migration(migrations.Migration):

    dependencies = [
        ('search', '0001_initial'),
    ]

    operations = [
        # Add external_id field to GeocodingCache
        migrations.AddField(
            model_name='geocodingcache',
            name='external_id',
            field=models.CharField(
                max_length=200,
                null=True,
                blank=True,
                db_index=True,
                help_text='External identifier for bbox-aware caching (e.g., bbox:hash)'
            ),
        ),
        
        # Create NegativeGeocodingCache model (missing from initial migration)
        migrations.CreateModel(
            name='NegativeGeocodingCache',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('query_text', models.CharField(help_text='Original search query that failed geocoding', max_length=500)),
                ('query_lower', models.CharField(db_index=True, help_text='Lowercase version of query for case-insensitive matching', max_length=500)),
                ('country_code', models.CharField(blank=True, db_index=True, help_text='ISO country code filter used in failed query (e.g., GB, US, FR)', max_length=3, null=True)),
                ('expires_at', models.DateTimeField(blank=True, help_text='When this negative cache entry expires (null = never expires)', null=True)),
                ('external_id', models.CharField(
                    max_length=200,
                    null=True,
                    blank=True,
                    db_index=True,
                    help_text='External identifier for bbox-aware negative caching (e.g., bbox:hash)'
                )),
                ('hit_count', models.IntegerField(default=0, help_text='Number of times this failed query was attempted again')),
                ('last_accessed', models.DateTimeField(auto_now=True, help_text='Last time someone tried to geocode this failed query')),
            ],
            options={
                'verbose_name': 'Negative Geocoding Cache Entry',
                'verbose_name_plural': 'Negative Geocoding Cache Entries',
                'db_table': 'search_negative_geocoding_cache',
            },
        ),
        
        # Add indexes for NegativeGeocodingCache
        migrations.AddIndex(
            model_name='negativegeocodingcache',
            index=models.Index(fields=['query_lower', 'country_code'], name='neg_geocache_query_country_idx'),
        ),
        migrations.AddIndex(
            model_name='negativegeocodingcache',
            index=models.Index(fields=['expires_at'], name='neg_geocache_expires_idx'),
        ),
        
        # Drop old unique constraint and create new ones that include external_id
        migrations.RunSQL(
            """
            -- Drop the old unique constraint that doesn't include external_id
            DROP INDEX IF EXISTS geocache_unique_query_country_coalesce;
            
            -- Create new unique constraint for GeocodingCache that includes external_id
            -- This allows same query+country to have different cache entries for different bbox
            CREATE UNIQUE INDEX geocache_unique_query_country_external_coalesce 
              ON search_geocoding_cache (query_lower, COALESCE(country_code, ''), COALESCE(external_id, ''));
            
            -- Create unique constraint for NegativeGeocodingCache
            CREATE UNIQUE INDEX neg_geocache_unique_query_country_external_coalesce 
              ON search_negative_geocoding_cache (query_lower, COALESCE(country_code, ''), COALESCE(external_id, ''));
            """,
            reverse_sql="""
            -- Restore old constraint and drop new ones
            DROP INDEX IF EXISTS geocache_unique_query_country_external_coalesce;
            DROP INDEX IF EXISTS neg_geocache_unique_query_country_external_coalesce;
            
            CREATE UNIQUE INDEX geocache_unique_query_country_coalesce 
              ON search_geocoding_cache (query_lower, COALESCE(country_code, ''));
            """,
            state_operations=[],
            hints={'engine_name': 'postgresql'}
        ),
        
        # Add database optimizations for new indexes
        migrations.RunSQL(
            """
            -- Optimize new tables
            ALTER TABLE search_negative_geocoding_cache SET (fillfactor = 90);
            ANALYZE search_geocoding_cache;
            ANALYZE search_negative_geocoding_cache;
            """,
            reverse_sql=migrations.RunSQL.noop,
            state_operations=[],
            hints={'engine_name': 'postgresql'}
        ),
    ]