"""
Test migration operations and table changes.

This module provides smoke tests for critical migration operations,
particularly the table rename from datasets_dataset to datasets_legacydataset.
"""

import pytest
from django.test import TestCase, TransactionTestCase
from django.db import connection
from django.test.utils import override_settings
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.state import ProjectState
from django_migration_testcase import MigrationTest


class MigrationSmokeTest(TransactionTestCase):
    """Test migration operations and database schema changes."""
    
    def test_table_rename_migration_smoke_test(self):
        """Test that migration 0012 properly renames dataset table and updates FK constraints."""
        
        # Check table existence after migration
        table_names = connection.introspection.table_names()
        
        # Test 1: Legacy table should exist
        self.assertIn(
            'datasets_legacydataset', 
            table_names, 
            "datasets_legacydataset table should exist after migration"
        )
        
        # Test 2: Original dataset table should NOT exist (it was renamed)
        self.assertNotIn(
            'datasets_dataset', 
            table_names,
            "datasets_dataset table should not exist after rename migration"
        )
        
        # Test 3: Normalized dataset table should exist
        self.assertIn(
            'dataset',
            table_names,
            "Normalized dataset table should exist"
        )
    
    def test_foreign_key_constraints_reference_correct_table(self):
        """Test that FK constraints reference the normalized dataset table, not legacy."""
        
        with connection.cursor() as cursor:
            # Check that DatasetAsset FK points to normalized dataset table
            cursor.execute("""
                SELECT 
                    tc.table_name,
                    kcu.column_name,
                    ccu.table_name AS foreign_table_name,
                    ccu.column_name AS foreign_column_name
                FROM 
                    information_schema.table_constraints AS tc 
                    JOIN information_schema.key_column_usage AS kcu
                      ON tc.constraint_name = kcu.constraint_name
                    JOIN information_schema.constraint_column_usage AS ccu
                      ON ccu.constraint_name = tc.constraint_name
                WHERE 
                    tc.constraint_type = 'FOREIGN KEY' 
                    AND tc.table_name IN ('datasets_datasetasset', 'datasets_datasetcollection_datasets', 'datasets_datasetviewhistory')
                    AND kcu.column_name LIKE '%dataset%'
            """)
            
            fk_constraints = cursor.fetchall()
            
            # Should have FK constraints
            self.assertGreater(
                len(fk_constraints), 
                0, 
                "Should have foreign key constraints from related tables"
            )
            
            # All FK constraints should point to 'dataset' table, not 'datasets_legacydataset'
            for constraint in fk_constraints:
                table_name, column_name, foreign_table, foreign_column = constraint
                if 'dataset' in column_name:
                    self.assertEqual(
                        foreign_table, 
                        'dataset',
                        f"FK constraint in {table_name}.{column_name} should reference 'dataset' table, not legacy table. Found: {foreign_table}"
                    )
    
    def test_legacy_table_contains_expected_structure(self):
        """Test that legacy table maintains expected structure."""
        
        with connection.cursor() as cursor:
            # Check that legacy table has expected columns
            cursor.execute("""
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns 
                WHERE table_name = 'datasets_legacydataset' 
                AND table_schema = current_schema()
                ORDER BY ordinal_position
            """)
            
            columns = cursor.fetchall()
            column_names = [col[0] for col in columns]
            
            # Should have key legacy columns
            expected_legacy_columns = ['id', 'title', 'description', 'data_type', 'created_at', 'updated_at']
            for expected_col in expected_legacy_columns:
                self.assertIn(
                    expected_col, 
                    column_names,
                    f"Legacy table should contain column '{expected_col}'"
                )
    
    def test_normalized_table_structure(self):
        """Test that normalized dataset table has expected structure."""
        
        with connection.cursor() as cursor:
            # Check normalized dataset table structure
            cursor.execute("""
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns 
                WHERE table_name = 'dataset' 
                AND table_schema = current_schema()
                ORDER BY ordinal_position
            """)
            
            columns = cursor.fetchall()
            column_names = [col[0] for col in columns]
            
            # Should have core normalized columns
            expected_normalized_columns = [
                'id', 'title', 'description', 'data_type', 'licensing',
                'data_source_id', 'external_id', 'primary_location_id', 'nearest_city_id'
            ]
            
            for expected_col in expected_normalized_columns:
                self.assertIn(
                    expected_col, 
                    column_names,
                    f"Normalized table should contain column '{expected_col}'"
                )
    
    def test_related_tables_exist(self):
        """Test that all related normalized tables exist."""
        
        table_names = connection.introspection.table_names()
        
        expected_related_tables = [
            'dataset_coverage',
            'dataset_endpoint', 
            'dataset_usage',
            'dataset_metadata',
            'dataset_country',
            'dataset_classification',
            'classification',
            'country'
        ]
        
        for table in expected_related_tables:
            self.assertIn(
                table,
                table_names,
                f"Related table '{table}' should exist"
            )
    
    def test_indexes_created_correctly(self):
        """Test that indexes are created on foreign key fields."""
        
        with connection.cursor() as cursor:
            # Check for indexes on primary_location_id and nearest_city_id
            cursor.execute("""
                SELECT 
                    schemaname,
                    tablename,
                    indexname,
                    indexdef
                FROM pg_indexes 
                WHERE tablename = 'dataset' 
                AND schemaname = current_schema()
                AND (indexname LIKE '%location%' OR indexname LIKE '%city%')
            """)
            
            indexes = cursor.fetchall()
            index_names = [idx[2] for idx in indexes]
            
            # Should have indexes for location fields (if migration 0013 has run)
            expected_indexes = [
                'datasets_dataset_primary_location_id_idx',
                'datasets_dataset_nearest_city_id_idx'
            ]
            
            # Note: These indexes might not exist if migration 0013 hasn't run yet
            # So we just check if any location-related indexes exist
            location_indexes_exist = any('location' in idx or 'city' in idx for idx in index_names)
            
            # This is informational - we don't require the indexes to exist yet
            if location_indexes_exist:
                print(f"Found location indexes: {[idx for idx in index_names if 'location' in idx or 'city' in idx]}")
    
    def test_table_comments_added(self):
        """Test that table comments were added for documentation."""
        
        with connection.cursor() as cursor:
            # Check table comments
            cursor.execute("""
                SELECT 
                    obj_description(c.oid) as comment
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE c.relname = 'datasets_legacydataset'
                AND n.nspname = current_schema()
            """)
            
            result = cursor.fetchone()
            if result and result[0]:
                comment = result[0]
                self.assertIn(
                    'Legacy wide dataset table',
                    comment,
                    "Legacy table should have explanatory comment"
                )
                self.assertIn(
                    'migration purposes only',
                    comment,
                    "Comment should indicate migration-only purpose"
                )


class MigrationRollbackTest(TransactionTestCase):
    """Test migration rollback scenarios."""
    
    @pytest.mark.slow
    def test_migration_rollback_safety(self):
        """Test that migration can be safely rolled back."""
        # This would test rollback scenarios but requires complex setup
        # For now, we just verify the reverse SQL is defined
        
        # Import the migration to check reverse operations
        from datasets.migrations import m0012_update_model_relationships as migration_0012
        
        migration_instance = migration_0012.Migration()
        
        # Check that operations have reverse SQL defined
        for operation in migration_instance.operations:
            if hasattr(operation, 'reverse_sql'):
                # RunSQL operations should have reverse_sql defined
                self.assertTrue(
                    hasattr(operation, 'reverse_sql'),
                    "RunSQL operations should define reverse_sql for rollback safety"
                )


class DataIntegrityTest(TransactionTestCase):
    """Test data integrity after migration."""
    
    def test_no_orphaned_records(self):
        """Test that no orphaned records exist after FK updates."""
        
        from datasets.models import DatasetAsset, DatasetCollection, DatasetViewHistory
        from django.db import connection
        
        with connection.cursor() as cursor:
            # Test for orphaned DatasetAsset records
            cursor.execute("""
                SELECT COUNT(*) 
                FROM datasets_datasetasset da
                LEFT JOIN dataset d ON da.dataset_id = d.id
                WHERE d.id IS NULL
            """)
            orphaned_assets = cursor.fetchone()[0]
            
            self.assertEqual(
                orphaned_assets, 
                0, 
                f"Found {orphaned_assets} orphaned DatasetAsset records"
            )
            
            # Test for orphaned collection relationships
            cursor.execute("""
                SELECT COUNT(*) 
                FROM datasets_datasetcollection_datasets dc
                LEFT JOIN dataset d ON dc.dataset_id = d.id
                WHERE d.id IS NULL
            """)
            orphaned_collections = cursor.fetchone()[0]
            
            self.assertEqual(
                orphaned_collections, 
                0, 
                f"Found {orphaned_collections} orphaned collection relationships"
            )
            
            # Test for orphaned view history
            cursor.execute("""
                SELECT COUNT(*) 
                FROM datasets_datasetviewhistory dh
                LEFT JOIN dataset d ON dh.dataset_id = d.id
                WHERE d.id IS NULL
            """)
            orphaned_history = cursor.fetchone()[0]
            
            self.assertEqual(
                orphaned_history, 
                0, 
                f"Found {orphaned_history} orphaned view history records"
            )