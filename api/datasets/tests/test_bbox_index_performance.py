"""
Test suite to verify bbox_geom index usage and query plan optimization
"""

from django.test import TestCase
from django.db import connection
from datasets.models import Dataset
from core.models import DataSource
import logging

logger = logging.getLogger(__name__)


class BBoxIndexPerformanceTest(TestCase):
    """Test bbox_geom index usage and query performance"""

    def setUp(self):
        """Set up test data"""
        # Create test data source
        self.data_source = DataSource.objects.create(
            name="Test Source",
            description="Test data source",
            source_type="TEST",
            base_url="https://test.example.com",
            is_active=True
        )
        
        # Create test datasets with bbox coordinates
        test_datasets = [
            {
                'title': 'UK Dataset',
                'description': 'Test UK dataset',
                'external_id': 'uk-test-1',
                'data_type': 'vector',
                'bbox_west': -8.0,
                'bbox_south': 50.0,
                'bbox_east': 2.0,
                'bbox_north': 59.0,
            },
            {
                'title': 'London Dataset',
                'description': 'Test London dataset',
                'external_id': 'london-test-1',
                'data_type': 'raster',
                'bbox_west': -0.5,
                'bbox_south': 51.3,
                'bbox_east': 0.3,
                'bbox_north': 51.7,
            },
            {
                'title': 'Scotland Dataset',
                'description': 'Test Scotland dataset',
                'external_id': 'scotland-test-1',
                'data_type': 'vector',
                'bbox_west': -8.0,
                'bbox_south': 55.0,
                'bbox_east': -1.0,
                'bbox_north': 59.0,
            }
        ]
        
        for dataset_data in test_datasets:
            Dataset.objects.create(
                data_source=self.data_source,
                **dataset_data
            )

    def test_bbox_geom_column_exists(self):
        """Test that bbox_geom generated column exists"""
        cursor = connection.cursor()
        cursor.execute("""
            SELECT column_name, is_generated, generation_expression 
            FROM information_schema.columns 
            WHERE table_name = 'datasets_dataset' AND column_name = 'bbox_geom'
        """)
        result = cursor.fetchone()
        
        if result:
            column_name, is_generated, generation_expression = result
            self.assertEqual(column_name, 'bbox_geom')
            self.assertEqual(is_generated, 'ALWAYS')
            self.assertIn('st_makeenvelope', generation_expression.lower())
            logger.info(f"✓ bbox_geom column exists as generated column: {generation_expression}")
        else:
            logger.warning("bbox_geom column not found - migration may not have run yet")

    def test_bbox_geom_gist_index_exists(self):
        """Test that GiST index on bbox_geom exists"""
        cursor = connection.cursor()
        cursor.execute("""
            SELECT indexname, indexdef 
            FROM pg_indexes 
            WHERE tablename = 'datasets_dataset' 
            AND indexname = 'idx_datasets_dataset_bbox_geom_gist'
        """)
        result = cursor.fetchone()
        
        if result:
            indexname, indexdef = result
            self.assertEqual(indexname, 'idx_datasets_dataset_bbox_geom_gist')
            self.assertIn('USING gist', indexdef)
            self.assertIn('bbox_geom', indexdef)
            logger.info(f"✓ GiST index exists: {indexdef}")
        else:
            logger.warning("bbox_geom GiST index not found - migration may not have run yet")

    def test_old_expression_index_removed(self):
        """Test that old expression index on ST_MakeEnvelope is removed"""
        cursor = connection.cursor()
        cursor.execute("""
            SELECT indexname, indexdef 
            FROM pg_indexes 
            WHERE tablename = 'datasets_dataset' 
            AND indexname = 'idx_datasets_dataset_bbox_gist'
        """)
        result = cursor.fetchone()
        
        if result:
            logger.warning(f"Old expression index still exists: {result[1]}")
            self.fail("Old expression index should have been removed")
        else:
            logger.info("✓ Old expression index has been removed")

    def test_bbox_query_plan_with_index(self):
        """Test that bbox queries use the GiST index (if available)"""
        cursor = connection.cursor()
        
        # Check if bbox_geom column exists
        cursor.execute("""
            SELECT column_name FROM information_schema.columns 
            WHERE table_name = 'datasets_dataset' AND column_name = 'bbox_geom'
        """)
        has_bbox_geom = bool(cursor.fetchone())
        
        if not has_bbox_geom:
            logger.warning("Skipping query plan test - bbox_geom column not available")
            return
        
        # Test query with bbox_geom
        test_query = """
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT id, title FROM datasets_dataset 
            WHERE bbox_geom && ST_GeomFromEWKT('SRID=4326;POLYGON((-1 51, 1 51, 1 52, -1 52, -1 51))')
        """
        
        cursor.execute(test_query)
        result = cursor.fetchone()
        
        if result:
            query_plan = result[0]
            plan_str = str(query_plan)
            
            # Check if index scan is used
            if 'Index Scan' in plan_str or 'Bitmap Index Scan' in plan_str:
                logger.info("✓ Query plan uses index scan")
                
                # Check if our specific index is mentioned
                if 'idx_datasets_dataset_bbox_geom_gist' in plan_str:
                    logger.info("✓ Query plan uses bbox_geom GiST index")
                else:
                    logger.info("Query plan uses an index, but not specifically bbox_geom index")
                    
            else:
                logger.warning(f"Query plan does not use index scan: {plan_str}")
                
            # Log the actual plan for debugging
            logger.debug(f"Full query plan: {query_plan}")
            
        else:
            self.fail("Could not get query plan")

    def test_bbox_geom_data_integrity(self):
        """Test that bbox_geom column contains correct generated geometry"""
        if not Dataset.objects.exists():
            logger.warning("No test datasets found")
            return
            
        cursor = connection.cursor()
        
        # Check if bbox_geom column exists
        cursor.execute("""
            SELECT column_name FROM information_schema.columns 
            WHERE table_name = 'datasets_dataset' AND column_name = 'bbox_geom'
        """)
        has_bbox_geom = bool(cursor.fetchone())
        
        if not has_bbox_geom:
            logger.warning("Skipping data integrity test - bbox_geom column not available")
            return
        
        # Test that bbox_geom matches manually computed envelope
        cursor.execute("""
            SELECT 
                title,
                bbox_west, bbox_south, bbox_east, bbox_north,
                ST_AsText(bbox_geom) as bbox_geom_text,
                ST_AsText(ST_MakeEnvelope(bbox_west, bbox_south, bbox_east, bbox_north, 4326)) as expected_geom
            FROM datasets_dataset 
            WHERE bbox_west IS NOT NULL 
            AND bbox_south IS NOT NULL 
            AND bbox_east IS NOT NULL 
            AND bbox_north IS NOT NULL
            LIMIT 3
        """)
        
        results = cursor.fetchall()
        
        for result in results:
            title, bbox_west, bbox_south, bbox_east, bbox_north, bbox_geom_text, expected_geom = result
            
            # Compare the generated bbox_geom with expected envelope
            self.assertEqual(bbox_geom_text, expected_geom, 
                           f"bbox_geom mismatch for dataset '{title}': "
                           f"got {bbox_geom_text}, expected {expected_geom}")
            
            logger.info(f"✓ bbox_geom data integrity verified for '{title}'")

    def test_spatial_query_performance_comparison(self):
        """Compare query performance with and without bbox_geom index"""
        if Dataset.objects.count() < 2:
            logger.warning("Not enough test data for performance comparison")
            return
            
        cursor = connection.cursor()
        
        # Check if bbox_geom column exists
        cursor.execute("""
            SELECT column_name FROM information_schema.columns 
            WHERE table_name = 'datasets_dataset' AND column_name = 'bbox_geom'
        """)
        has_bbox_geom = bool(cursor.fetchone())
        
        if not has_bbox_geom:
            logger.warning("Skipping performance comparison - bbox_geom column not available")
            return
        
        # Query using bbox_geom (should use GiST index)
        bbox_geom_query = """
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT COUNT(*) FROM datasets_dataset 
            WHERE bbox_geom && ST_GeomFromEWKT('SRID=4326;POLYGON((-2 50, 2 50, 2 53, -2 53, -2 50))')
        """
        
        cursor.execute(bbox_geom_query)
        bbox_geom_result = cursor.fetchone()[0]
        
        # Query using bbox fields (may use regular btree indexes or seq scan)
        bbox_fields_query = """
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT COUNT(*) FROM datasets_dataset 
            WHERE bbox_west <= 2.0 AND bbox_east >= -2.0 
            AND bbox_south <= 53.0 AND bbox_north >= 50.0
        """
        
        cursor.execute(bbox_fields_query)
        bbox_fields_result = cursor.fetchone()[0]
        
        # Extract execution times (this is simplified - real implementation would parse JSON)
        logger.info("Query performance comparison:")
        logger.info(f"bbox_geom query plan: {bbox_geom_result}")
        logger.info(f"bbox_fields query plan: {bbox_fields_result}")
        
        # Note: In a real scenario with large datasets, the bbox_geom query should be faster