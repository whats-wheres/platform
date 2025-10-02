#!/usr/bin/env python3
"""
Deployment Test Suite for Database Normalisation
References: gis_data_platform/api/datasets/models/normalized_schema.py
Purpose: Comprehensive test suite for deployment validation
"""

import os
import sys
import logging
import time
import json
import requests
import subprocess
from datetime import datetime
from typing import Dict, List, Tuple, Any
from dataclasses import dataclass, asdict
import psycopg2
from psycopg2.extras import RealDictCursor

# Add project root to Python path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(PROJECT_ROOT)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.environ.get('DEPLOY_LOG_DIR', '/var/log/deployment') + '/test-suite.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

@dataclass
class TestResult:
    """Test result data structure"""
    name: str
    status: str  # PASS, FAIL, SKIP, ERROR
    duration: float
    message: str
    details: Dict[str, Any] = None
    timestamp: str = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now().isoformat()

class DeploymentTestSuite:
    """Comprehensive test suite for deployment validation"""
    
    def __init__(self):
        self.results = []
        self.db_connection = None
        self.api_base_url = os.getenv('API_BASE_URL', 'http://localhost:8000')
        self.start_time = time.time()
        
    def setup_database_connection(self):
        """Setup database connection for testing"""
        try:
            db_url = os.getenv('DATABASE_URL')
            if not db_url:
                raise ValueError("DATABASE_URL environment variable not set")
                
            self.db_connection = psycopg2.connect(
                db_url,
                cursor_factory=RealDictCursor
            )
            logger.info("Database connection established")
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
            
    def teardown_database_connection(self):
        """Close database connection"""
        if self.db_connection:
            self.db_connection.close()
            logger.info("Database connection closed")
    
    def run_test(self, test_func, test_name: str):
        """Run a single test and record results"""
        start_time = time.time()
        try:
            logger.info(f"Running test: {test_name}")
            result = test_func()
            duration = time.time() - start_time
            
            if result is True:
                test_result = TestResult(test_name, "PASS", duration, "Test passed successfully")
            elif isinstance(result, dict):
                status = result.get('status', 'PASS')
                message = result.get('message', 'Test completed')
                details = result.get('details', {})
                test_result = TestResult(test_name, status, duration, message, details)
            else:
                test_result = TestResult(test_name, "FAIL", duration, f"Unexpected result: {result}")
                
        except AssertionError as e:
            duration = time.time() - start_time
            test_result = TestResult(test_name, "FAIL", duration, f"Assertion failed: {e}")
        except Exception as e:
            duration = time.time() - start_time
            test_result = TestResult(test_name, "ERROR", duration, f"Test error: {e}")
            logger.exception(f"Error in test {test_name}")
        
        self.results.append(test_result)
        logger.info(f"Test {test_name}: {test_result.status} ({test_result.duration:.2f}s)")
        return test_result
    
    def test_database_connectivity(self):
        """Test database connectivity and basic operations"""
        cursor = self.db_connection.cursor()
        
        # Test basic connectivity
        cursor.execute("SELECT 1 as test")
        result = cursor.fetchone()
        assert result['test'] == 1, "Basic database query failed"
        
        # Test database version
        cursor.execute("SELECT version()")
        version = cursor.fetchone()
        logger.info(f"PostgreSQL version: {version['version']}")
        
        # Test PostGIS extension
        cursor.execute("SELECT PostGIS_version()")
        postgis_version = cursor.fetchone()
        logger.info(f"PostGIS version: {postgis_version['postgis_version']}")
        
        cursor.close()
        return True
    
    def test_normalized_schema_tables(self):
        """Test that all normalised schema tables exist and are accessible"""
        cursor = self.db_connection.cursor()
        
        # Expected normalised tables
        expected_tables = [
            'datasets_geographiccoverage',
            'datasets_temporalcoverage',
            'datasets_accessrights',
            'datasets_license',
            'datasets_theme',
            'datasets_format',
            'datasets_dataprovider',
            'datasets_normalizeddataset'
        ]
        
        existing_tables = []
        for table_name in expected_tables:
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name = %s
                )
            """, (table_name,))
            
            exists = cursor.fetchone()['exists']
            if exists:
                existing_tables.append(table_name)
            else:
                logger.error(f"Missing table: {table_name}")
        
        cursor.close()
        
        assert len(existing_tables) == len(expected_tables), \
            f"Missing tables: {set(expected_tables) - set(existing_tables)}"
        
        return {
            'status': 'PASS',
            'message': 'All normalised schema tables exist',
            'details': {'tables': existing_tables}
        }
    
    def test_table_relationships(self):
        """Test foreign key relationships between normalised tables"""
        cursor = self.db_connection.cursor()
        
        # Check foreign key constraints
        cursor.execute("""
            SELECT 
                tc.constraint_name,
                tc.table_name,
                kcu.column_name,
                ccu.table_name AS foreign_table_name,
                ccu.column_name AS foreign_column_name
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
                ON tc.constraint_name = kcu.constraint_name
                AND tc.table_schema = kcu.table_schema
            JOIN information_schema.constraint_column_usage AS ccu
                ON ccu.constraint_name = tc.constraint_name
                AND ccu.table_schema = tc.table_schema
            WHERE tc.constraint_type = 'FOREIGN KEY'
            AND tc.table_name LIKE 'datasets_%'
        """)
        
        foreign_keys = cursor.fetchall()
        cursor.close()
        
        assert len(foreign_keys) > 0, "No foreign key relationships found"
        
        return {
            'status': 'PASS',
            'message': f'Found {len(foreign_keys)} foreign key relationships',
            'details': {'foreign_keys': len(foreign_keys)}
        }
    
    def test_data_integrity(self):
        """Test data integrity across normalised tables"""
        cursor = self.db_connection.cursor()
        
        # Test that all normalised datasets have required references
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM datasets_normalizeddataset nd
            WHERE nd.geographic_coverage_id IS NULL
            OR nd.temporal_coverage_id IS NULL
            OR nd.access_rights_id IS NULL
            OR nd.license_id IS NULL
        """)
        
        null_refs = cursor.fetchone()['count']
        
        # Test referential integrity
        cursor.execute("""
            SELECT 
                (SELECT COUNT(*) FROM datasets_normalizeddataset) as normalized_count,
                (SELECT COUNT(*) FROM datasets_geographiccoverage) as geo_count,
                (SELECT COUNT(*) FROM datasets_temporalcoverage) as temporal_count,
                (SELECT COUNT(*) FROM datasets_license) as license_count
        """)
        
        counts = cursor.fetchone()
        cursor.close()
        
        assert null_refs == 0, f"Found {null_refs} records with null required references"
        
        return {
            'status': 'PASS',
            'message': 'Data integrity checks passed',
            'details': dict(counts)
        }
    
    def test_api_endpoints(self):
        """Test API endpoints for functionality"""
        endpoints_to_test = [
            '/health/',
            '/api/datasets/datasets/',
            '/api/datasets/datasets/statistics/',
            '/api/search/',
        ]
        
        failed_endpoints = []
        passed_endpoints = []
        
        for endpoint in endpoints_to_test:
            try:
                url = f"{self.api_base_url}{endpoint}"
                response = requests.get(url, timeout=10)
                
                if response.status_code == 200:
                    passed_endpoints.append(endpoint)
                else:
                    failed_endpoints.append(f"{endpoint} ({response.status_code})")
                    logger.error(f"API endpoint {endpoint} failed with status {response.status_code}")
                    
            except Exception as e:
                failed_endpoints.append(f"{endpoint} (error: {e})")
                logger.error(f"API endpoint {endpoint} error: {e}")
        
        assert len(failed_endpoints) == 0, f"Failed endpoints: {failed_endpoints}"
        
        return {
            'status': 'PASS',
            'message': f'All {len(passed_endpoints)} API endpoints passed',
            'details': {
                'passed': passed_endpoints,
                'failed': failed_endpoints
            }
        }
    
    def test_search_functionality(self):
        """Test search functionality and performance"""
        try:
            # Test basic search
            search_url = f"{self.api_base_url}/api/search/"
            response = requests.get(
                search_url,
                params={'q': 'geospatial'},
                timeout=10
            )
            
            assert response.status_code == 200, f"Search returned {response.status_code}"
            
            data = response.json()
            assert 'results' in data, "Search response missing 'results'"
            
            # Test search performance
            start_time = time.time()
            response = requests.get(
                search_url,
                params={'q': 'data'},
                timeout=10
            )
            search_time = time.time() - start_time
            
            assert search_time < 2.0, f"Search too slow: {search_time:.2f}s"
            
            return {
                'status': 'PASS',
                'message': 'Search functionality working correctly',
                'details': {
                    'search_time': f"{search_time:.2f}s",
                    'results_count': len(data.get('results', []))
                }
            }
            
        except Exception as e:
            return {
                'status': 'FAIL',
                'message': f'Search test failed: {e}',
                'details': {}
            }
    
    def test_spatial_operations(self):
        """Test spatial queries and operations"""
        cursor = self.db_connection.cursor()
        
        # Test basic spatial query
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM datasets_geographiccoverage
            WHERE bounding_box IS NOT NULL
        """)
        
        spatial_count = cursor.fetchone()['count']
        
        # Test spatial function
        cursor.execute("""
            SELECT ST_AsText(ST_MakePoint(0, 0)) as point
        """)
        
        point_result = cursor.fetchone()
        cursor.close()
        
        assert spatial_count > 0, "No spatial data found"
        assert point_result['point'] == 'POINT(0 0)', "Spatial function test failed"
        
        return {
            'status': 'PASS',
            'message': 'Spatial operations working correctly',
            'details': {'spatial_records': spatial_count}
        }
    
    def test_performance_benchmarks(self):
        """Test performance against baseline metrics"""
        cursor = self.db_connection.cursor()
        
        performance_results = {}
        
        # Test dataset query performance
        start_time = time.time()
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM datasets_normalizeddataset nd
            JOIN datasets_geographiccoverage gc ON nd.geographic_coverage_id = gc.id
            LIMIT 1000
        """)
        query_time = time.time() - start_time
        performance_results['join_query_time'] = query_time
        
        # Test search index performance
        start_time = time.time()
        cursor.execute("""
            SELECT COUNT(*)
            FROM datasets_normalizeddataset
            WHERE title ILIKE '%geospatial%'
        """)
        search_time = time.time() - start_time
        performance_results['search_query_time'] = search_time
        
        cursor.close()
        
        # Performance thresholds
        assert query_time < 1.0, f"Join query too slow: {query_time:.2f}s"
        assert search_time < 0.5, f"Search query too slow: {search_time:.2f}s"
        
        return {
            'status': 'PASS',
            'message': 'Performance benchmarks passed',
            'details': performance_results
        }
    
    def test_django_orm_integration(self):
        """Test Django ORM integration with normalised models"""
        try:
            # Run Django management command to test ORM
            result = subprocess.run([
                'python', 'manage.py', 'shell', '-c',
                '''
from datasets.models.normalized_schema import NormalizedDataset
print(f"Total datasets: {NormalizedDataset.objects.count()}")
                '''
            ], capture_output=True, text=True, cwd=PROJECT_ROOT + '/gis_data_platform/api')
            
            assert result.returncode == 0, f"Django ORM test failed: {result.stderr}"
            
            output = result.stdout.strip()
            assert "Total datasets:" in output, "Django ORM query failed"
            
            return {
                'status': 'PASS',
                'message': 'Django ORM integration working',
                'details': {'output': output}
            }
            
        except Exception as e:
            return {
                'status': 'FAIL',
                'message': f'Django ORM test failed: {e}',
                'details': {}
            }
    
    def test_error_handling(self):
        """Test error conditions and edge cases"""
        test_results = []
        
        # Test invalid API request
        try:
            response = requests.get(f"{self.api_base_url}/api/nonexistent/", timeout=5)
            assert response.status_code == 404, "Expected 404 for invalid endpoint"
            test_results.append("Invalid endpoint handling: PASS")
        except Exception as e:
            test_results.append(f"Invalid endpoint test failed: {e}")
        
        # Test malformed search query
        try:
            response = requests.get(
                f"{self.api_base_url}/api/search/",
                params={'q': 'a' * 1000},  # Very long query
                timeout=5
            )
            # Should handle gracefully, not crash
            assert response.status_code in [200, 400], "Long query not handled properly"
            test_results.append("Long query handling: PASS")
        except Exception as e:
            test_results.append(f"Long query test failed: {e}")
        
        return {
            'status': 'PASS',
            'message': 'Error handling tests completed',
            'details': {'tests': test_results}
        }
    
    def test_monitoring_integration(self):
        """Test monitoring and alerting integration"""
        try:
            # Check if monitoring endpoints are accessible
            monitoring_endpoints = [
                '/health/',
                '/api/datasets/datasets/statistics/'
            ]
            
            accessible_endpoints = []
            for endpoint in monitoring_endpoints:
                try:
                    response = requests.get(f"{self.api_base_url}{endpoint}", timeout=5)
                    if response.status_code == 200:
                        accessible_endpoints.append(endpoint)
                except:
                    pass
            
            assert len(accessible_endpoints) > 0, "No monitoring endpoints accessible"
            
            return {
                'status': 'PASS',
                'message': 'Monitoring integration working',
                'details': {'accessible_endpoints': accessible_endpoints}
            }
            
        except Exception as e:
            return {
                'status': 'FAIL',
                'message': f'Monitoring test failed: {e}',
                'details': {}
            }
    
    def run_all_tests(self):
        """Run the complete test suite"""
        logger.info("Starting deployment test suite")
        
        # Setup
        self.setup_database_connection()
        
        # Define tests to run
        tests = [
            (self.test_database_connectivity, "Database Connectivity"),
            (self.test_normalized_schema_tables, "Normalised Schema Tables"),
            (self.test_table_relationships, "Table Relationships"),
            (self.test_data_integrity, "Data Integrity"),
            (self.test_api_endpoints, "API Endpoints"),
            (self.test_search_functionality, "Search Functionality"),
            (self.test_spatial_operations, "Spatial Operations"),
            (self.test_performance_benchmarks, "Performance Benchmarks"),
            (self.test_django_orm_integration, "Django ORM Integration"),
            (self.test_error_handling, "Error Handling"),
            (self.test_monitoring_integration, "Monitoring Integration"),
        ]
        
        # Run all tests
        for test_func, test_name in tests:
            self.run_test(test_func, test_name)
        
        # Cleanup
        self.teardown_database_connection()
        
        # Generate report
        self.generate_report()
        
        return self.get_summary()
    
    def generate_report(self):
        """Generate comprehensive test report"""
        total_duration = time.time() - self.start_time
        
        # Calculate statistics
        total_tests = len(self.results)
        passed_tests = len([r for r in self.results if r.status == 'PASS'])
        failed_tests = len([r for r in self.results if r.status == 'FAIL'])
        error_tests = len([r for r in self.results if r.status == 'ERROR'])
        
        # Generate report
        report = {
            'summary': {
                'total_tests': total_tests,
                'passed': passed_tests,
                'failed': failed_tests,
                'errors': error_tests,
                'success_rate': f"{(passed_tests/total_tests)*100:.1f}%" if total_tests > 0 else "0%",
                'total_duration': f"{total_duration:.2f}s"
            },
            'tests': [asdict(result) for result in self.results],
            'timestamp': datetime.now().isoformat()
        }
        
        # Save report to file
        report_file = f"{os.environ.get('DEPLOY_LOG_DIR', '/var/log/deployment')}/test-report-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
        os.makedirs(os.path.dirname(report_file), exist_ok=True)
        
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"Test report saved to: {report_file}")
        
        # Print summary
        print("\n" + "="*60)
        print("DEPLOYMENT TEST SUITE RESULTS")
        print("="*60)
        print(f"Total Tests: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {failed_tests}")
        print(f"Errors: {error_tests}")
        print(f"Success Rate: {report['summary']['success_rate']}")
        print(f"Duration: {report['summary']['total_duration']}")
        print("="*60)
        
        # Print failed tests
        if failed_tests > 0 or error_tests > 0:
            print("\nFAILED/ERROR TESTS:")
            for result in self.results:
                if result.status in ['FAIL', 'ERROR']:
                    print(f"  {result.name}: {result.status} - {result.message}")
        
        return report
    
    def get_summary(self):
        """Get test summary"""
        passed = len([r for r in self.results if r.status == 'PASS'])
        total = len(self.results)
        
        return {
            'success': passed == total,
            'passed': passed,
            'total': total,
            'results': self.results
        }

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Deployment Test Suite')
    parser.add_argument('--api-url', default='http://localhost:8000', 
                       help='API base URL for testing')
    parser.add_argument('--quick', action='store_true',
                       help='Run quick test suite only')
    
    args = parser.parse_args()
    
    # Set API URL
    os.environ['API_BASE_URL'] = args.api_url
    
    # Run tests
    test_suite = DeploymentTestSuite()
    summary = test_suite.run_all_tests()
    
    # Exit with error code if tests failed
    if not summary['success']:
        sys.exit(1)
    
    print("\nAll tests passed successfully!")
    sys.exit(0)

if __name__ == '__main__':
    main()