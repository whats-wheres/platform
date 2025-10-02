# Generated for model relationship updates and GlobalGazetteer integration

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    atomic = False

    dependencies = [
        ('datasets', '0011_add_country_alpha2'),
    ]

    operations = [
        # WARNING: DATA INTEGRITY RISK - The following FK/M2M field alterations assume
        # that the new normalized Dataset model has been populated with equivalent records
        # that have the same primary keys as the LegacyDataset records they replace.
        # If this is not the case, the foreign key changes below will create orphaned records.
        
        # Verify FK integrity before proceeding
        migrations.RunSQL(
            """
            -- Check if any DatasetAsset records would become orphaned
            DO $$
            DECLARE
                orphaned_assets INTEGER;
                orphaned_collections INTEGER;  
                orphaned_history INTEGER;
            BEGIN
                SELECT COUNT(*) INTO orphaned_assets
                FROM datasets_datasetasset da
                LEFT JOIN dataset d ON da.dataset_id = d.id
                WHERE d.id IS NULL;
                
                SELECT COUNT(*) INTO orphaned_collections
                FROM datasets_datasetcollection_datasets dc
                LEFT JOIN dataset d ON dc.dataset_id = d.id  
                WHERE d.id IS NULL;
                
                SELECT COUNT(*) INTO orphaned_history
                FROM datasets_datasetviewhistory dh
                LEFT JOIN dataset d ON dh.dataset_id = d.id
                WHERE d.id IS NULL;
                
                IF orphaned_assets > 0 OR orphaned_collections > 0 OR orphaned_history > 0 THEN
                    RAISE EXCEPTION 'DATA INTEGRITY VIOLATION: % orphaned assets, % orphaned collections, % orphaned history records found. Migration halted.',
                        orphaned_assets, orphaned_collections, orphaned_history;
                END IF;
                
                RAISE NOTICE 'FK integrity check passed: No orphaned records found';
            END $$;
            """,
            reverse_sql="",
        ),
        
        # Add comprehensive safety checks before table rename
        migrations.RunSQL(
            """
            -- Comprehensive safety checks before renaming dataset table
            DO $$
            DECLARE
                datasets_dataset_exists BOOLEAN;
                dataset_exists BOOLEAN;
                legacy_exists BOOLEAN;
                record_count INTEGER;
            BEGIN
                -- Check if source table exists
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = current_schema() 
                    AND table_name = 'datasets_dataset'
                ) INTO datasets_dataset_exists;
                
                -- Check if target normalized table exists
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = current_schema() 
                    AND table_name = 'dataset'
                ) INTO dataset_exists;
                
                -- Check if legacy table already exists
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = current_schema() 
                    AND table_name = 'datasets_legacydataset'
                ) INTO legacy_exists;
                
                -- Safety checks
                IF NOT datasets_dataset_exists THEN
                    RAISE EXCEPTION 'SOURCE TABLE CHECK FAILED: datasets_dataset table does not exist';
                END IF;
                
                IF NOT dataset_exists THEN
                    RAISE EXCEPTION 'TARGET TABLE CHECK FAILED: normalized dataset table does not exist';
                END IF;
                
                IF legacy_exists THEN
                    RAISE EXCEPTION 'LEGACY TABLE CHECK FAILED: datasets_legacydataset already exists - potential duplicate migration';
                END IF;
                
                -- Check record count for safety
                EXECUTE 'SELECT COUNT(*) FROM datasets_dataset' INTO record_count;
                RAISE NOTICE 'TABLE RENAME SAFETY CHECK: Found % records in datasets_dataset table', record_count;
                
                RAISE NOTICE 'All safety checks passed - proceeding with table rename';
            END $$;
            """,
            reverse_sql="",
        ),
        
        # Rename the old Dataset table to LegacyDataset
        migrations.RunSQL(
            "ALTER TABLE datasets_dataset RENAME TO datasets_legacydataset;",
            reverse_sql="ALTER TABLE datasets_legacydataset RENAME TO datasets_dataset;",
        ),
        
        # Add GlobalGazetteer foreign keys to the normalized Dataset model
        # Note: db_index=False prevents Django from auto-creating indexes since we create them manually with CONCURRENTLY
        migrations.AddField(
            model_name='dataset',
            name='primary_location',
            field=models.ForeignKey(
                blank=True,
                help_text='Primary geographic location context',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='primary_datasets',
                to='datasets.globalgazetteer',
                db_index=False  # Prevent auto-index creation
            ),
        ),
        migrations.AddField(
            model_name='dataset',
            name='nearest_city',
            field=models.ForeignKey(
                blank=True,
                help_text='Nearest major city for geographic context',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='nearby_datasets',
                to='datasets.globalgazetteer',
                db_index=False  # Prevent auto-index creation
            ),
        ),
        
        # Update DatasetAsset foreign key to point to new normalized Dataset
        migrations.AlterField(
            model_name='datasetasset',
            name='dataset',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='assets',
                to='datasets.dataset'
            ),
        ),
        
        # Update DatasetCollection many-to-many to point to new normalized Dataset
        migrations.AlterField(
            model_name='datasetcollection',
            name='datasets',
            field=models.ManyToManyField(
                blank=True,
                related_name='collections',
                to='datasets.dataset'
            ),
        ),
        
        # Update DatasetViewHistory foreign key to point to new normalized Dataset
        migrations.AlterField(
            model_name='datasetviewhistory',
            name='dataset',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='view_history',
                to='datasets.dataset'
            ),
        ),
        
        # Note: Indexes for primary_location_id and nearest_city_id are created in migration 0013
        # to separate CONCURRENTLY operations from schema changes
        
        # Add comments for clarity
        migrations.RunSQL(
            """
            COMMENT ON TABLE datasets_legacydataset IS 'Legacy wide dataset table - preserved for migration purposes only';
            COMMENT ON COLUMN dataset.primary_location_id IS 'Optional reference to primary geographic location from GlobalGazetteer';
            COMMENT ON COLUMN dataset.nearest_city_id IS 'Optional reference to nearest major city from GlobalGazetteer';
            """,
            reverse_sql="",
        ),
        
        # Note: Additional views need manual updates during deployment:
        # - gis_data_platform/api/search/search_views.py (raw SQL references datasets_dataset)
        # - gis_data_platform/api/semantic_search/views.py (raw SQL references datasets_dataset)  
        # - gis_data_platform/api/datasets/datasets_views.py (table existence checks)
        # These should be coordinated with the deployment to avoid intermediate breakage.
    ]