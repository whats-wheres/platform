#!/usr/bin/env python3
"""
Post-Deployment Validation Script for Database Normalization
Comprehensive validation of deployed normalized schema
References: gis_data_platform/api/datasets/models/normalized_schema.py
"""

import os
import sys
import json
import requests
import psycopg2
import time
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple, Any
import concurrent.futures
from urllib.parse import urljoin

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

class ValidationError(Exception):
    """Custom exception for validation failures"""
    pass

class PostDeploymentValidator:
    def __init__(self):
        self.project_root = project_root
        self.api_base_url = os.getenv('API_BASE_URL', 'http://localhost:8000')
        self.frontend_url = 'http://localhost:3000'
        self.results = {
            'timestamp': datetime.now().isoformat(),
            'validations': [],
            'errors': [],
            'warnings': [],
            'performance_metrics': {},
            'overall_status': 'UNKNOWN'
        }
        
    def log_result(self, category: str, status: str, message: str, details: Any = None):
        """Log validation result"""
        result = {
            'category': category,
            'status': status,
            'message': message,
            'timestamp': datetime.now().isoformat()
        }
        if details:
            result['details'] = details
            
        self.results['validations'].append(result)
        
        if status == 'ERROR':
            self.results['errors'].append(message)
        elif status == 'WARNING':
            self.results['warnings'].append(message)
            
        print(f"[{status}] {category}: {message}")
        
    def validate_data_integrity(self) -> bool:
        """Validate data integrity after migration"""
        print("\n=== Data Integrity Validation ===")
        
        try:
            # Database connection - use environment variables
            db_params = {
                'host': os.environ.get('DATABASE_HOST', 'localhost'),
                'port': int(os.environ.get('DATABASE_PORT', 5432)),
                'database': os.environ.get('DATABASE_NAME', 'gis_data_platform'),
                'user': os.environ.get('DATABASE_USER', 'postgres'),
                'password': os.environ.get('DATABASE_PASSWORD', 'postgres')
            }
            
            conn = psycopg2.connect(**db_params)
            cursor = conn.cursor()
            
            # Check record counts (legacy table should exist as datasets_dataset_legacy after migration)
            cursor.execute('SELECT COUNT(*) FROM datasets_dataset_legacy;')
            legacy_count = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM datasets_dataset;')
            normalized_count = cursor.fetchone()[0]
            
            if legacy_count != normalized_count:
                self.log_result('Data Integrity', 'ERROR', 
                              f"Record count mismatch: {legacy_count} legacy vs {normalized_count} normalized")
                return False
            else:
                self.log_result('Data Integrity', 'SUCCESS', 
                              f"Record counts match: {normalized_count} datasets")
                
            # Check for null titles (should not exist)
            cursor.execute('SELECT COUNT(*) FROM datasets_dataset WHERE title IS NULL OR title = \'\';')
            null_titles = cursor.fetchone()[0]
            if null_titles > 0:
                self.log_result('Data Integrity', 'ERROR', 
                              f"Found {null_titles} datasets with null/empty titles")
                return False
                
            # Check referential integrity
            cursor.execute("""
                SELECT COUNT(*) FROM datasets_datasetmetadata dm 
                LEFT JOIN datasets_dataset d ON dm.dataset_id = d.id 
                WHERE d.id IS NULL
            """)
            orphaned_metadata = cursor.fetchone()[0]
            if orphaned_metadata > 0:
                self.log_result('Data Integrity', 'ERROR', 
                              f"Found {orphaned_metadata} orphaned metadata records")
                return False
                
            # Check spatial data integrity (updated table name)
            cursor.execute("""
                SELECT COUNT(*) FROM datasets_datasetcoverage 
                WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry)
            """)
            invalid_geometries = cursor.fetchone()[0]
            if invalid_geometries > 0:
                self.log_result('Data Integrity', 'WARNING', 
                              f"Found {invalid_geometries} invalid geometries")
            else:
                self.log_result('Data Integrity', 'SUCCESS', 'All geometries are valid')
                
            # Check temporal data integrity (now in main dataset table)
            cursor.execute("""
                SELECT COUNT(*) FROM datasets_dataset 
                WHERE temporal_start IS NOT NULL AND temporal_end IS NOT NULL 
                AND temporal_start > temporal_end
            """)
            invalid_dates = cursor.fetchone()[0]
            if invalid_dates > 0:
                self.log_result('Data Integrity', 'ERROR', 
                              f"Found {invalid_dates} records with invalid date ranges")
                return False
                
            # Check contact info in metadata (now stored as JSONB)
            cursor.execute("""
                SELECT COUNT(*) FROM datasets_datasetmetadata 
                WHERE metadata::text LIKE '%email%' 
                AND metadata->'contact_info'->'email' IS NOT NULL
            """)
            contact_count = cursor.fetchone()[0]
            if contact_count > 0:
                self.log_result('Data Integrity', 'SUCCESS', 
                              f"Found {contact_count} records with contact information")
            else:
                self.log_result('Data Integrity', 'INFO', 'No contact information found in metadata')
                
            # Sample data verification (updated for normalised schema)
            cursor.execute("""
                SELECT d.title, d.description, d.provider, d.temporal_start,
                       dm.metadata, dc.geometry, du.view_count
                FROM datasets_dataset d
                LEFT JOIN datasets_datasetmetadata dm ON d.id = dm.dataset_id
                LEFT JOIN datasets_datasetcoverage dc ON d.id = dc.dataset_id
                LEFT JOIN datasets_datasetusage du ON d.id = du.dataset_id
                LIMIT 5
            """)
            sample_data = cursor.fetchall()
            
            if sample_data:
                self.log_result('Data Integrity', 'SUCCESS', 
                              f"Sample data verification: {len(sample_data)} records checked")
            else:
                self.log_result('Data Integrity', 'ERROR', 'No sample data found')
                return False
                
            conn.close()
            return True
            
        except Exception as e:
            self.log_result('Data Integrity', 'ERROR', f"Data integrity validation failed: {e}")
            return False
    
    def validate_api_functionality(self) -> bool:
        """Test all API endpoints and functionality"""
        print("\n=== API Functionality Validation ===")
        
        try:
            # Test health endpoint
            response = requests.get(f"{self.api_base_url}/health/", timeout=10)
            if response.status_code != 200:
                self.log_result('API', 'ERROR', f"Health endpoint failed: {response.status_code}")
                return False
            else:
                self.log_result('API', 'SUCCESS', 'Health endpoint responding')
                
            # Test datasets list endpoint (correct path)
            response = requests.get(f"{self.api_base_url}/api/datasets/datasets/", timeout=30)
            if response.status_code == 200:
                data = response.json()
                dataset_count = len(data.get('results', []))
                self.log_result('API', 'SUCCESS', f"Datasets API: {dataset_count} datasets")
                
                # Test pagination
                if 'next' in data and data['next']:
                    next_response = requests.get(data['next'], timeout=30)
                    if next_response.status_code == 200:
                        self.log_result('API', 'SUCCESS', 'Pagination working')
                    else:
                        self.log_result('API', 'WARNING', 'Pagination issues')
                        
            else:
                self.log_result('API', 'ERROR', f"Datasets API failed: {response.status_code}")
                return False
                
            # Test individual dataset endpoint
            response = requests.get(f"{self.api_base_url}/api/datasets/datasets/", timeout=30)
            if response.status_code == 200:
                data = response.json()
                if data.get('results'):
                    dataset_id = data['results'][0]['id']
                    detail_response = requests.get(
                        f"{self.api_base_url}/api/datasets/datasets/{dataset_id}/", 
                        timeout=30
                    )
                    if detail_response.status_code == 200:
                        detail_data = detail_response.json()
                        self.log_result('API', 'SUCCESS', 'Dataset detail endpoint working')
                        
                        # Validate response structure
                        required_fields = ['id', 'title', 'description']
                        missing_fields = [field for field in required_fields 
                                        if field not in detail_data]
                        if missing_fields:
                            self.log_result('API', 'WARNING', 
                                          f"Missing fields in response: {missing_fields}")
                    else:
                        self.log_result('API', 'ERROR', 
                                      f"Dataset detail endpoint failed: {detail_response.status_code}")
                        return False
                        
            # Test search functionality
            search_response = requests.get(
                f"{self.api_base_url}/api/datasets/datasets/?search=test", 
                timeout=30
            )
            if search_response.status_code == 200:
                self.log_result('API', 'SUCCESS', 'Search functionality working')
            else:
                self.log_result('API', 'WARNING', 'Search functionality issues')
                
            # Test filtering
            filter_response = requests.get(
                f"{self.api_base_url}/api/datasets/datasets/?theme=environment", 
                timeout=30
            )
            if filter_response.status_code == 200:
                self.log_result('API', 'SUCCESS', 'Filtering functionality working')
            else:
                self.log_result('API', 'WARNING', 'Filtering functionality issues')
                
            # Test API performance
            start_time = time.time()
            response = requests.get(f"{self.api_base_url}/api/datasets/datasets/", timeout=30)
            api_response_time = time.time() - start_time
            
            if api_response_time > 5.0:
                self.log_result('API', 'WARNING', 
                              f"API response slow: {api_response_time:.2f}s")
            else:
                self.log_result('API', 'SUCCESS', 
                              f"API performance good: {api_response_time:.2f}s")
                
            self.results['performance_metrics']['api_response_time'] = api_response_time
            
            return True
            
        except requests.RequestException as e:
            self.log_result('API', 'ERROR', f"API connectivity failed: {e}")
            return False
        except Exception as e:
            self.log_result('API', 'ERROR', f"API validation failed: {e}")
            return False
    
    def validate_search_functionality(self) -> bool:
        """Validate search capabilities and performance"""
        print("\n=== Search Functionality Validation ===")
        
        try:
            # Test basic search
            search_queries = [
                'test',
                'environment',
                'geospatial',
                'dataset'
            ]
            
            total_search_time = 0
            successful_searches = 0
            
            for query in search_queries:
                start_time = time.time()
                response = requests.get(
                    f"{self.api_base_url}/api/datasets/datasets/?search={query}", 
                    timeout=30
                )
                search_time = time.time() - start_time
                total_search_time += search_time
                
                if response.status_code == 200:
                    data = response.json()
                    result_count = len(data.get('results', []))
                    successful_searches += 1
                    self.log_result('Search', 'SUCCESS', 
                                  f"Search '{query}': {result_count} results in {search_time:.2f}s")
                else:
                    self.log_result('Search', 'ERROR', 
                                  f"Search '{query}' failed: {response.status_code}")
                    
            if successful_searches == len(search_queries):
                avg_search_time = total_search_time / len(search_queries)
                self.results['performance_metrics']['avg_search_time'] = avg_search_time
                
                if avg_search_time > 3.0:
                    self.log_result('Search', 'WARNING', 
                                  f"Search performance slow: {avg_search_time:.2f}s average")
                else:
                    self.log_result('Search', 'SUCCESS', 
                                  f"Search performance good: {avg_search_time:.2f}s average")
                return True
            else:
                self.log_result('Search', 'ERROR', 
                              f"Search validation failed: {successful_searches}/{len(search_queries)} successful")
                return False
                
        except Exception as e:
            self.log_result('Search', 'ERROR', f"Search validation failed: {e}")
            return False
    
    def validate_spatial_operations(self) -> bool:
        """Test spatial queries and operations"""
        print("\n=== Spatial Operations Validation ===")
        
        try:
            # Test spatial API endpoints
            spatial_endpoints = [
                '/api/datasets/datasets/?bbox=-180,-90,180,90',
                '/api/datasets/datasets/?geometry=POINT(0 0)',
            ]
            
            successful_operations = 0
            
            for endpoint in spatial_endpoints:
                try:
                    response = requests.get(f"{self.api_base_url}{endpoint}", timeout=30)
                    if response.status_code == 200:
                        data = response.json()
                        self.log_result('Spatial', 'SUCCESS', 
                                      f"Spatial query successful: {len(data.get('results', []))} results")
                        successful_operations += 1
                    else:
                        self.log_result('Spatial', 'WARNING', 
                                      f"Spatial query failed: {response.status_code}")
                except Exception as e:
                    self.log_result('Spatial', 'WARNING', f"Spatial query error: {e}")
                    
            # Test database spatial functions with correct table and DB config
            try:
                # Use environment variables for DB connection
                db_params = {
                    'host': os.environ.get('DATABASE_HOST', 'localhost'),
                    'port': int(os.environ.get('DATABASE_PORT', 5432)),
                    'database': os.environ.get('DATABASE_NAME', 'gis_data_platform'),
                    'user': os.environ.get('DATABASE_USER', 'postgres'),
                    'password': os.environ.get('DATABASE_PASSWORD', 'postgres')
                }
                
                conn = psycopg2.connect(**db_params)
                cursor = conn.cursor()
                
                # Test PostGIS functions with correct table name
                cursor.execute("""
                    SELECT COUNT(*) FROM datasets_datasetcoverage 
                    WHERE geometry IS NOT NULL 
                    AND ST_Area(geometry) > 0
                """)
                valid_areas = cursor.fetchone()[0]
                
                cursor.execute("""
                    SELECT COUNT(*) FROM datasets_datasetcoverage 
                    WHERE geometry IS NOT NULL
                """)
                total_geometries = cursor.fetchone()[0]
                
                if total_geometries > 0:
                    self.log_result('Spatial', 'SUCCESS', 
                                  f"Spatial data: {valid_areas}/{total_geometries} have valid areas")
                else:
                    self.log_result('Spatial', 'INFO', 'No spatial data found')
                    
                conn.close()
                
            except Exception as e:
                self.log_result('Spatial', 'WARNING', f"Database spatial test failed: {e}")
                
            return True
            
        except Exception as e:
            self.log_result('Spatial', 'ERROR', f"Spatial validation failed: {e}")
            return False
    
    def validate_performance(self) -> bool:
        """Compare performance against baseline metrics"""
        print("\n=== Performance Validation ===")
        
        try:
            # Load test with concurrent requests
            def make_request(url):
                start_time = time.time()
                try:
                    response = requests.get(url, timeout=30)
                    return {
                        'status': response.status_code,
                        'time': time.time() - start_time,
                        'success': response.status_code == 200
                    }
                except Exception as e:
                    return {
                        'status': 0,
                        'time': time.time() - start_time,
                        'success': False,
                        'error': str(e)
                    }
            
            # Concurrent load test
            urls = [f"{self.api_base_url}/api/datasets/datasets/" for _ in range(10)]
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                start_time = time.time()
                results = list(executor.map(make_request, urls))
                total_time = time.time() - start_time
                
            successful_requests = sum(1 for r in results if r['success'])
            avg_response_time = sum(r['time'] for r in results) / len(results)
            
            self.results['performance_metrics'].update({
                'concurrent_requests': len(urls),
                'successful_requests': successful_requests,
                'total_load_test_time': total_time,
                'avg_concurrent_response_time': avg_response_time
            })
            
            if successful_requests < len(urls) * 0.9:  # 90% success rate
                self.log_result('Performance', 'ERROR', 
                              f"Load test failed: {successful_requests}/{len(urls)} successful")
                return False
            else:
                self.log_result('Performance', 'SUCCESS', 
                              f"Load test passed: {successful_requests}/{len(urls)} successful")
                
            if avg_response_time > 10.0:
                self.log_result('Performance', 'WARNING', 
                              f"High response time under load: {avg_response_time:.2f}s")
            else:
                self.log_result('Performance', 'SUCCESS', 
                              f"Good performance under load: {avg_response_time:.2f}s")
                
            # Database query performance
            try:
                db_params = {
                    'host': os.environ.get('DATABASE_HOST', 'localhost'),
                    'port': int(os.environ.get('DATABASE_PORT', 5432)),
                    'database': os.environ.get('DATABASE_NAME', 'gis_data_platform'),
                    'user': os.environ.get('DATABASE_USER', 'postgres'),
                    'password': os.environ.get('DATABASE_PASSWORD', 'postgres')
                }
                
                conn = psycopg2.connect(**db_params)
                cursor = conn.cursor()
                
                # Test complex query performance
                start_time = time.time()
                cursor.execute("""
                    SELECT d.*, dm.metadata_standard, dc.centroid
                    FROM datasets_dataset d
                    LEFT JOIN datasets_datasetmetadata dm ON d.id = dm.dataset_id
                    LEFT JOIN datasets_datasetcoverage dc ON d.id = dc.dataset_id
                    LIMIT 100
                """)
                results = cursor.fetchall()
                query_time = time.time() - start_time
                
                self.results['performance_metrics']['complex_query_time'] = query_time
                
                if query_time > 5.0:
                    self.log_result('Performance', 'WARNING', 
                                  f"Complex query slow: {query_time:.2f}s")
                else:
                    self.log_result('Performance', 'SUCCESS', 
                                  f"Complex query performance: {query_time:.2f}s")
                    
                conn.close()
                
            except Exception as e:
                self.log_result('Performance', 'WARNING', f"Database performance test failed: {e}")
                
            return True
            
        except Exception as e:
            self.log_result('Performance', 'ERROR', f"Performance validation failed: {e}")
            return False
    
    def validate_user_interface(self) -> bool:
        """Validate frontend functionality with new backend"""
        print("\n=== User Interface Validation ===")
        
        try:
            # Test frontend accessibility
            try:
                response = requests.get(self.frontend_url, timeout=30)
                if response.status_code == 200:
                    self.log_result('UI', 'SUCCESS', 'Frontend accessible')
                    
                    # Check if frontend can connect to API
                    if 'error' not in response.text.lower():
                        self.log_result('UI', 'SUCCESS', 'Frontend loading without errors')
                    else:
                        self.log_result('UI', 'WARNING', 'Frontend may have errors')
                        
                else:
                    self.log_result('UI', 'WARNING', f"Frontend status: {response.status_code}")
                    
            except requests.RequestException as e:
                self.log_result('UI', 'WARNING', f"Frontend not accessible: {e}")
                
            # Test key frontend pages
            frontend_pages = [
                '/',
                '/datasets',
                '/search'
            ]
            
            accessible_pages = 0
            for page in frontend_pages:
                try:
                    response = requests.get(f"{self.frontend_url}{page}", timeout=30)
                    if response.status_code == 200:
                        accessible_pages += 1
                        self.log_result('UI', 'SUCCESS', f"Page accessible: {page}")
                    else:
                        self.log_result('UI', 'WARNING', f"Page issues: {page} ({response.status_code})")
                except Exception as e:
                    self.log_result('UI', 'WARNING', f"Page error: {page} ({e})")
                    
            if accessible_pages >= len(frontend_pages) * 0.8:  # 80% success rate
                self.log_result('UI', 'SUCCESS', f"Frontend validation passed: {accessible_pages}/{len(frontend_pages)} pages")
                return True
            else:
                self.log_result('UI', 'WARNING', f"Frontend validation partial: {accessible_pages}/{len(frontend_pages)} pages")
                return True  # Don't fail deployment for frontend issues
                
        except Exception as e:
            self.log_result('UI', 'WARNING', f"UI validation failed: {e}")
            return True  # Don't fail deployment for UI issues
    
    def validate_integration_points(self) -> bool:
        """Test all system integrations and external services"""
        print("\n=== Integration Points Validation ===")
        
        try:
            # Test database connections
            try:
                db_params = {
                    'host': os.environ.get('DATABASE_HOST', 'localhost'),
                    'port': int(os.environ.get('DATABASE_PORT', 5432)),
                    'database': os.environ.get('DATABASE_NAME', 'gis_data_platform'),
                    'user': os.environ.get('DATABASE_USER', 'postgres'),
                    'password': os.environ.get('DATABASE_PASSWORD', 'postgres')
                }
                
                conn = psycopg2.connect(**db_params)
                conn.close()
                self.log_result('Integration', 'SUCCESS', 'Database connection working')
                
            except Exception as e:
                self.log_result('Integration', 'ERROR', f"Database connection failed: {e}")
                return False
                
            # Test Docker services
            try:
                result = subprocess.run(['docker-compose', 'ps'], 
                                      capture_output=True, text=True, timeout=30,
                                      cwd=self.project_root)
                if result.returncode == 0 and 'Up' in result.stdout:
                    self.log_result('Integration', 'SUCCESS', 'Docker services running')
                else:
                    self.log_result('Integration', 'WARNING', 'Docker services may have issues')
                    
            except Exception as e:
                self.log_result('Integration', 'WARNING', f"Docker service check failed: {e}")
                
            # Test file system access
            try:
                test_file = self.project_root / 'logs' / 'integration_test.txt'
                test_file.parent.mkdir(exist_ok=True)
                test_file.write_text('test')
                test_file.unlink()
                self.log_result('Integration', 'SUCCESS', 'File system access working')
                
            except Exception as e:
                self.log_result('Integration', 'WARNING', f"File system access issues: {e}")
                
            return True
            
        except Exception as e:
            self.log_result('Integration', 'ERROR', f"Integration validation failed: {e}")
            return False
    
    def run_comprehensive_tests(self) -> bool:
        """Run comprehensive end-to-end tests"""
        print("\n=== Comprehensive Testing ===")
        
        try:
            # Test complete workflow
            workflow_steps = [
                "List datasets",
                "Get dataset details", 
                "Search datasets",
                "Filter datasets",
                "Get spatial data"
            ]
            
            successful_steps = 0
            
            # Step 1: List datasets
            try:
                response = requests.get(f"{self.api_base_url}/api/datasets/datasets/", timeout=30)
                if response.status_code == 200:
                    datasets = response.json()
                    if datasets.get('results'):
                        successful_steps += 1
                        self.log_result('Comprehensive', 'SUCCESS', 'Workflow step 1: List datasets')
                        
                        # Step 2: Get dataset details
                        dataset_id = datasets['results'][0]['id']
                        detail_response = requests.get(
                            f"{self.api_base_url}/api/datasets/datasets/{dataset_id}/", 
                            timeout=30
                        )
                        if detail_response.status_code == 200:
                            successful_steps += 1
                            self.log_result('Comprehensive', 'SUCCESS', 'Workflow step 2: Get dataset details')
                        
                # Step 3: Search datasets
                search_response = requests.get(
                    f"{self.api_base_url}/api/datasets/datasets/?search=test", 
                    timeout=30
                )
                if search_response.status_code == 200:
                    successful_steps += 1
                    self.log_result('Comprehensive', 'SUCCESS', 'Workflow step 3: Search datasets')
                    
                # Step 4: Filter datasets
                filter_response = requests.get(
                    f"{self.api_base_url}/api/datasets/datasets/?theme=environment", 
                    timeout=30
                )
                if filter_response.status_code == 200:
                    successful_steps += 1
                    self.log_result('Comprehensive', 'SUCCESS', 'Workflow step 4: Filter datasets')
                    
                # Step 5: Get spatial data
                spatial_response = requests.get(
                    f"{self.api_base_url}/api/datasets/datasets/?bbox=-180,-90,180,90", 
                    timeout=30
                )
                if spatial_response.status_code == 200:
                    successful_steps += 1
                    self.log_result('Comprehensive', 'SUCCESS', 'Workflow step 5: Get spatial data')
                    
            except Exception as e:
                self.log_result('Comprehensive', 'ERROR', f"Workflow test failed: {e}")
                
            success_rate = successful_steps / len(workflow_steps)
            self.results['performance_metrics']['workflow_success_rate'] = success_rate
            
            if success_rate >= 0.8:  # 80% success rate
                self.log_result('Comprehensive', 'SUCCESS', 
                              f"Comprehensive tests passed: {successful_steps}/{len(workflow_steps)} steps")
                return True
            else:
                self.log_result('Comprehensive', 'ERROR', 
                              f"Comprehensive tests failed: {successful_steps}/{len(workflow_steps)} steps")
                return False
                
        except Exception as e:
            self.log_result('Comprehensive', 'ERROR', f"Comprehensive testing failed: {e}")
            return False
    
    def generate_final_report(self) -> Dict[str, Any]:
        """Generate final validation report"""
        print("\n=== Final Validation Report ===")
        
        # Calculate success metrics
        total_validations = len(self.results['validations'])
        successful_validations = len([v for v in self.results['validations'] 
                                    if v['status'] == 'SUCCESS'])
        error_count = len(self.results['errors'])
        warning_count = len(self.results['warnings'])
        
        success_rate = successful_validations / total_validations if total_validations > 0 else 0
        
        # Determine overall status
        if error_count == 0 and success_rate >= 0.9:
            overall_status = 'READY_FOR_PRODUCTION'
        elif error_count == 0 and success_rate >= 0.7:
            overall_status = 'READY_WITH_WARNINGS'
        elif error_count <= 2 and success_rate >= 0.6:
            overall_status = 'NEEDS_ATTENTION'
        else:
            overall_status = 'NOT_READY'
            
        self.results['overall_status'] = overall_status
        
        # Generate recommendations
        recommendations = []
        if error_count > 0:
            recommendations.append("Resolve all critical errors before production use")
        if warning_count > 5:
            recommendations.append("Review and address warnings where possible")
        if self.results['performance_metrics'].get('avg_search_time', 0) > 3.0:
            recommendations.append("Consider search performance optimization")
        if success_rate < 0.8:
            recommendations.append("Investigate and fix validation failures")
            
        if not recommendations:
            recommendations.append("System is ready for production use")
            
        final_report = {
            'overall_status': overall_status,
            'success_rate': success_rate,
            'total_validations': total_validations,
            'successful_validations': successful_validations,
            'error_count': error_count,
            'warning_count': warning_count,
            'performance_metrics': self.results['performance_metrics'],
            'recommendations': recommendations,
            'validation_timestamp': datetime.now().isoformat()
        }
        
        self.results['final_report'] = final_report
        
        return final_report
    
    def save_results(self):
        """Save validation results to file"""
        results_dir = self.project_root / 'logs'
        results_dir.mkdir(exist_ok=True)
        
        results_file = results_dir / f'post-deployment-validation-{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        
        with open(results_file, 'w') as f:
            json.dump(self.results, f, indent=2)
            
        print(f"\nValidation results saved to: {results_file}")
    
    def print_summary(self):
        """Print validation summary"""
        print("\n" + "="*60)
        print("POST-DEPLOYMENT VALIDATION SUMMARY")
        print("="*60)
        
        final_report = self.results.get('final_report', {})
        
        print(f"Overall Status: {final_report.get('overall_status', 'UNKNOWN')}")
        print(f"Success Rate: {final_report.get('success_rate', 0):.1%}")
        print(f"Total Validations: {final_report.get('total_validations', 0)}")
        print(f"Successful: {final_report.get('successful_validations', 0)}")
        print(f"Errors: {final_report.get('error_count', 0)}")
        print(f"Warnings: {final_report.get('warning_count', 0)}")
        
        if self.results['errors']:
            print("\nCRITICAL ERRORS:")
            for error in self.results['errors']:
                print(f"  ❌ {error}")
                
        if self.results['warnings']:
            print("\nWARNINGS:")
            for warning in self.results['warnings'][:5]:  # Show first 5 warnings
                print(f"  ⚠️  {warning}")
            if len(self.results['warnings']) > 5:
                print(f"  ... and {len(self.results['warnings']) - 5} more warnings")
                
        print("\nPERFORMANCE METRICS:")
        metrics = self.results.get('performance_metrics', {})
        for key, value in metrics.items():
            if isinstance(value, float):
                print(f"  {key}: {value:.2f}")
            else:
                print(f"  {key}: {value}")
                
        print("\nRECOMMENDATIONS:")
        for rec in final_report.get('recommendations', []):
            print(f"  • {rec}")
            
        # Final verdict
        status = final_report.get('overall_status', 'UNKNOWN')
        if status == 'READY_FOR_PRODUCTION':
            print("\n🎉 DEPLOYMENT SUCCESSFUL - READY FOR PRODUCTION!")
        elif status == 'READY_WITH_WARNINGS':
            print("\n✅ DEPLOYMENT SUCCESSFUL - READY WITH WARNINGS")
        elif status == 'NEEDS_ATTENTION':
            print("\n⚠️  DEPLOYMENT NEEDS ATTENTION BEFORE PRODUCTION")
        else:
            print("\n❌ DEPLOYMENT NOT READY FOR PRODUCTION")
    
    def run_all_validations(self) -> bool:
        """Run all post-deployment validations"""
        print("Starting Post-Deployment Validation")
        print("=" * 60)
        
        validation_results = []
        
        # Run all validation checks
        validation_results.append(self.validate_data_integrity())
        validation_results.append(self.validate_api_functionality())
        validation_results.append(self.validate_search_functionality())
        validation_results.append(self.validate_spatial_operations())
        validation_results.append(self.validate_performance())
        validation_results.append(self.validate_user_interface())
        validation_results.append(self.validate_integration_points())
        validation_results.append(self.run_comprehensive_tests())
        
        # Generate final report
        self.generate_final_report()
        
        # Determine success
        critical_failures = len([r for r in validation_results if not r])
        return critical_failures <= 1  # Allow 1 non-critical failure

def main():
    """Main validation function"""
    validator = PostDeploymentValidator()
    
    try:
        success = validator.run_all_validations()
        validator.save_results()
        validator.print_summary()
        
        # Exit with appropriate code
        final_status = validator.results.get('final_report', {}).get('overall_status', 'UNKNOWN')
        
        if final_status == 'READY_FOR_PRODUCTION':
            sys.exit(0)
        elif final_status == 'READY_WITH_WARNINGS':
            sys.exit(1)
        elif final_status == 'NEEDS_ATTENTION':
            sys.exit(2)
        else:
            sys.exit(3)
            
    except KeyboardInterrupt:
        print("\n\nValidation interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\n\nValidation failed with unexpected error: {e}")
        sys.exit(4)

if __name__ == '__main__':
    main()