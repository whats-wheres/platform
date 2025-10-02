#!/usr/bin/env python3
"""
Pre-Deployment Validation Script for Database Normalization
Comprehensive validation to ensure system readiness for production deployment
References: gis_data_platform/api/datasets/models/normalized_schema.py
"""

import os
import sys
import json
import subprocess
import psycopg2
import requests
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Any

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

class ValidationError(Exception):
    """Custom exception for validation failures"""
    pass

class PreDeploymentValidator:
    def __init__(self):
        self.project_root = project_root
        self.results = {
            'timestamp': datetime.now().isoformat(),
            'validations': [],
            'errors': [],
            'warnings': [],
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
        
    def validate_environment_setup(self) -> bool:
        """Validate basic environment setup"""
        print("\n=== Environment Setup Validation ===")
        
        try:
            # Check project structure
            required_files = [
                'docker-compose.yml',
                'gis_data_platform/api/manage.py',
                'gis_data_platform/api/datasets/models/normalized_schema.py',
                'docs/database-normalization/sql/normalized-schema.sql'
            ]
            
            missing_files = []
            for file_path in required_files:
                if not (self.project_root / file_path).exists():
                    missing_files.append(file_path)
                    
            if missing_files:
                self.log_result('Environment', 'ERROR', 
                              f"Missing required files: {', '.join(missing_files)}")
                return False
            else:
                self.log_result('Environment', 'SUCCESS', 'All required files present')
                
            # Check Python dependencies
            try:
                import django
                import psycopg2
                import requests
                self.log_result('Environment', 'SUCCESS', 'Python dependencies available')
            except ImportError as e:
                self.log_result('Environment', 'ERROR', f"Missing Python dependency: {e}")
                return False
                
            return True
            
        except Exception as e:
            self.log_result('Environment', 'ERROR', f"Environment validation failed: {e}")
            return False
    
    def validate_docker_services(self) -> bool:
        """Validate Docker services are running and healthy"""
        print("\n=== Docker Services Validation ===")
        
        try:
            # Check if Docker is available
            result = subprocess.run(['docker', '--version'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode != 0:
                self.log_result('Docker', 'ERROR', 'Docker is not available')
                return False
                
            # Check if docker compose V2 is available (prefer V2)
            result = subprocess.run(['docker', 'compose', 'version'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode != 0:
                # Fallback to legacy docker-compose
                result = subprocess.run(['docker-compose', '--version'], 
                                      capture_output=True, text=True, timeout=10)
                if result.returncode != 0:
                    self.log_result('Docker', 'ERROR', 'Docker Compose is not available')
                    return False
                
            # Check running services (try V2 first, then legacy)
            result = subprocess.run(['docker', 'compose', 'ps'], 
                                  capture_output=True, text=True, timeout=30,
                                  cwd=self.project_root)
            if result.returncode != 0:
                result = subprocess.run(['docker-compose', 'ps'], 
                                      capture_output=True, text=True, timeout=30,
                                      cwd=self.project_root)
            
            if result.returncode != 0:
                self.log_result('Docker', 'ERROR', 'Failed to check Docker services')
                return False
                
            services_output = result.stdout
            required_services = ['db', 'api', 'frontend']
            running_services = []
            
            for service in required_services:
                if service in services_output and 'Up' in services_output:
                    running_services.append(service)
                    
            if len(running_services) != len(required_services):
                missing_services = set(required_services) - set(running_services)
                self.log_result('Docker', 'ERROR', 
                              f"Services not running: {', '.join(missing_services)}")
                return False
            else:
                self.log_result('Docker', 'SUCCESS', 'All required services are running')
                
            return True
            
        except subprocess.TimeoutExpired:
            self.log_result('Docker', 'ERROR', 'Docker command timed out')
            return False
        except Exception as e:
            self.log_result('Docker', 'ERROR', f"Docker validation failed: {e}")
            return False
    
    def validate_database_health(self) -> bool:
        """Validate database connectivity and health"""
        print("\n=== Database Health Validation ===")
        
        try:
            # Database connection parameters - use environment variables or defaults
            db_params = {
                'host': os.environ.get('DATABASE_HOST', 'localhost'),
                'port': int(os.environ.get('DATABASE_PORT', 5432)),
                'database': os.environ.get('DATABASE_NAME', 'gis_data_platform'),
                'user': os.environ.get('DATABASE_USER', 'postgres'),
                'password': os.environ.get('DATABASE_PASSWORD', 'postgres')
            }
            
            # Test database connection
            conn = psycopg2.connect(**db_params)
            cursor = conn.cursor()
            
            # Check database version
            cursor.execute('SELECT version();')
            version = cursor.fetchone()[0]
            self.log_result('Database', 'SUCCESS', f"Database connected: {version[:50]}...")
            
            # Check PostGIS extension
            cursor.execute("SELECT extname FROM pg_extension WHERE extname = 'postgis';")
            if cursor.fetchone():
                self.log_result('Database', 'SUCCESS', 'PostGIS extension available')
            else:
                self.log_result('Database', 'ERROR', 'PostGIS extension not found')
                return False
                
            # Check current schema state
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name LIKE 'datasets_%'
            """)
            tables = cursor.fetchall()
            
            # Check if legacy table exists (correct table name)
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name = 'datasets_dataset'
            """)
            legacy_exists = cursor.fetchone() is not None
            
            if legacy_exists:
                # Check legacy table record count
                cursor.execute('SELECT COUNT(*) FROM datasets_dataset;')
                legacy_count = cursor.fetchone()[0]
                self.log_result('Database', 'SUCCESS', 
                              f"Legacy table exists with {legacy_count} records")
            else:
                self.log_result('Database', 'WARNING', 'Legacy table not found')
                
            # Check for normalized tables (corrected table names)
            normalized_tables = [
                'datasets_dataset', 'datasets_datasetmetadata', 'datasets_datasetcoverage',
                'datasets_datasetusage', 'datasets_datasetendpoint', 'datasets_country',
                'datasets_datasetcountry', 'datasets_classification', 'datasets_datasetclassification'
            ]
            
            existing_normalized = []
            for table in normalized_tables:
                cursor.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name = %s
                """, (table,))
                if cursor.fetchone():
                    existing_normalized.append(table)
                    
            if existing_normalized:
                self.log_result('Database', 'WARNING', 
                              f"Normalized tables already exist: {', '.join(existing_normalized)}")
            else:
                self.log_result('Database', 'SUCCESS', 'No conflicting normalized tables found')
                
            # Check database performance
            start_time = time.time()
            cursor.execute('SELECT COUNT(*) FROM datasets_dataset;')
            query_time = time.time() - start_time
            
            if query_time > 5.0:
                self.log_result('Database', 'WARNING', 
                              f"Database query slow: {query_time:.2f}s")
            else:
                self.log_result('Database', 'SUCCESS', 
                              f"Database performance good: {query_time:.2f}s")
                
            conn.close()
            return True
            
        except psycopg2.Error as e:
            self.log_result('Database', 'ERROR', f"Database connection failed: {e}")
            return False
        except Exception as e:
            self.log_result('Database', 'ERROR', f"Database validation failed: {e}")
            return False
    
    def validate_application_health(self) -> bool:
        """Validate application health and API connectivity"""
        print("\n=== Application Health Validation ===")
        
        try:
            # Test API health endpoint
            try:
                api_base_url = os.getenv('API_BASE_URL', 'http://localhost:8000')
                response = requests.get(f'{api_base_url}/health/', timeout=10)
                if response.status_code == 200:
                    self.log_result('Application', 'SUCCESS', 'API health endpoint responding')
                else:
                    self.log_result('Application', 'ERROR', 
                                  f"API health endpoint failed: {response.status_code}")
                    return False
            except requests.RequestException as e:
                self.log_result('Application', 'ERROR', f"API not accessible: {e}")
                return False
                
            # Test datasets API endpoint (correct path)
            try:
                response = requests.get(f'{api_base_url}/api/datasets/datasets/', timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    self.log_result('Application', 'SUCCESS', 
                                  f"Datasets API responding with {len(data.get('results', []))} datasets")
                else:
                    self.log_result('Application', 'WARNING', 
                                  f"Datasets API status: {response.status_code}")
            except Exception as e:
                self.log_result('Application', 'WARNING', f"Datasets API test failed: {e}")
                
            # Test frontend availability
            try:
                response = requests.get('http://localhost:3000/', timeout=10)
                if response.status_code == 200:
                    self.log_result('Application', 'SUCCESS', 'Frontend responding')
                else:
                    self.log_result('Application', 'WARNING', 
                                  f"Frontend status: {response.status_code}")
            except requests.RequestException as e:
                self.log_result('Application', 'WARNING', f"Frontend not accessible: {e}")
                
            return True
            
        except Exception as e:
            self.log_result('Application', 'ERROR', f"Application validation failed: {e}")
            return False
    
    def validate_backup_systems(self) -> bool:
        """Validate backup systems and procedures"""
        print("\n=== Backup Systems Validation ===")
        
        try:
            # Check backup directory exists
            backup_dir = self.project_root / 'backups'
            if not backup_dir.exists():
                backup_dir.mkdir(parents=True)
                self.log_result('Backup', 'SUCCESS', 'Created backup directory')
            else:
                self.log_result('Backup', 'SUCCESS', 'Backup directory exists')
                
            # Test database backup capability
            try:
                # Try docker compose V2 first, then legacy
                result = subprocess.run([
                    'docker', 'compose', 'exec', '-T', 'db', 
                    'pg_dump', '--version'
                ], capture_output=True, text=True, timeout=30, cwd=self.project_root)
                
                if result.returncode != 0:
                    result = subprocess.run([
                        'docker-compose', 'exec', '-T', 'db', 
                        'pg_dump', '--version'
                    ], capture_output=True, text=True, timeout=30, cwd=self.project_root)
                
                if result.returncode == 0:
                    self.log_result('Backup', 'SUCCESS', 'Database backup tools available')
                else:
                    self.log_result('Backup', 'ERROR', 'Database backup tools not available')
                    return False
            except subprocess.TimeoutExpired:
                self.log_result('Backup', 'ERROR', 'Database backup test timed out')
                return False
                
            # Check disk space
            try:
                result = subprocess.run(['df', '-h', str(self.project_root)], 
                                      capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    lines = result.stdout.strip().split('\n')
                    if len(lines) > 1:
                        space_info = lines[1].split()
                        available = space_info[3] if len(space_info) > 3 else 'Unknown'
                        self.log_result('Backup', 'SUCCESS', f"Available disk space: {available}")
                    else:
                        self.log_result('Backup', 'WARNING', 'Could not determine disk space')
                else:
                    self.log_result('Backup', 'WARNING', 'Could not check disk space')
            except:
                self.log_result('Backup', 'WARNING', 'Disk space check not available on this system')
                
            return True
            
        except Exception as e:
            self.log_result('Backup', 'ERROR', f"Backup validation failed: {e}")
            return False
    
    def validate_deployment_scripts(self) -> bool:
        """Validate deployment scripts are present and executable"""
        print("\n=== Deployment Scripts Validation ===")
        
        try:
            scripts_dir = self.project_root / 'scripts' / 'deploy'
            required_scripts = [
                'database-migration.sql',
                'post-deployment-validation.py',
                'rollback-procedures.sh',
                'user-communication.py'
            ]
            
            missing_scripts = []
            for script in required_scripts:
                script_path = scripts_dir / script
                if not script_path.exists():
                    missing_scripts.append(script)
                    
            if missing_scripts:
                self.log_result('Scripts', 'ERROR', 
                              f"Missing deployment scripts: {', '.join(missing_scripts)}")
                return False
            else:
                self.log_result('Scripts', 'SUCCESS', 'All deployment scripts present')
                
            # Check Django management command
            django_command = (self.project_root / 'gis_data_platform' / 'api' / 
                            'datasets' / 'management' / 'commands' / 'deploy_normalized_schema.py')
            if django_command.exists():
                self.log_result('Scripts', 'SUCCESS', 'Django deployment command present')
            else:
                self.log_result('Scripts', 'ERROR', 'Django deployment command missing')
                return False
                
            return True
            
        except Exception as e:
            self.log_result('Scripts', 'ERROR', f"Scripts validation failed: {e}")
            return False
    
    def validate_team_readiness(self) -> bool:
        """Validate team readiness and documentation"""
        print("\n=== Team Readiness Validation ===")
        
        try:
            # Check documentation exists
            docs_dir = self.project_root / 'docs' / 'database-normalization'
            required_docs = [
                'README.md',
                'deployment-plan.md',
                'rollback-procedures.md'
            ]
            
            missing_docs = []
            for doc in required_docs:
                if not (docs_dir / doc).exists():
                    missing_docs.append(doc)
                    
            if missing_docs:
                self.log_result('Documentation', 'WARNING', 
                              f"Missing documentation: {', '.join(missing_docs)}")
            else:
                self.log_result('Documentation', 'SUCCESS', 'All documentation present')
                
            # Check if deployment plan exists
            deployment_plan = self.project_root / 'docs' / 'deployment' / 'production-deployment-plan.md'
            if deployment_plan.exists():
                self.log_result('Documentation', 'SUCCESS', 'Production deployment plan available')
            else:
                self.log_result('Documentation', 'WARNING', 'Production deployment plan missing')
                
            return True
            
        except Exception as e:
            self.log_result('Team', 'ERROR', f"Team readiness validation failed: {e}")
            return False
    
    def generate_risk_assessment(self) -> Dict[str, Any]:
        """Generate risk assessment based on validation results"""
        print("\n=== Risk Assessment ===")
        
        risk_factors = []
        mitigation_strategies = []
        
        # Analyse validation results for risks
        error_count = len(self.results['errors'])
        warning_count = len(self.results['warnings'])
        
        if error_count > 0:
            risk_factors.append(f"Critical validation failures: {error_count}")
            mitigation_strategies.append("Resolve all critical issues before deployment")
            
        if warning_count > 3:
            risk_factors.append(f"Multiple warnings: {warning_count}")
            mitigation_strategies.append("Review and address warnings where possible")
            
        # Specific risk assessments
        if any('Database' in error['category'] for error in self.results['validations'] 
               if error.get('status') == 'ERROR'):
            risk_factors.append("Database connectivity issues")
            mitigation_strategies.append("Ensure database is stable before deployment")
            
        if any('Backup' in error['category'] for error in self.results['validations'] 
               if error.get('status') == 'ERROR'):
            risk_factors.append("Backup system issues")
            mitigation_strategies.append("Critical: Fix backup systems before deployment")
            
        risk_level = 'HIGH' if error_count > 0 else 'MEDIUM' if warning_count > 2 else 'LOW'
        
        risk_assessment = {
            'risk_level': risk_level,
            'risk_factors': risk_factors,
            'mitigation_strategies': mitigation_strategies,
            'recommendation': 'GO' if risk_level == 'LOW' else 'NO-GO' if risk_level == 'HIGH' else 'CAUTION'
        }
        
        self.log_result('Risk Assessment', 'INFO', f"Risk Level: {risk_level}")
        self.log_result('Risk Assessment', 'INFO', f"Recommendation: {risk_assessment['recommendation']}")
        
        return risk_assessment
    
    def run_all_validations(self) -> bool:
        """Run all validation checks"""
        print("Starting Pre-Deployment Validation")
        print("=" * 50)
        
        validation_results = []
        
        # Run all validation checks
        validation_results.append(self.validate_environment_setup())
        validation_results.append(self.validate_docker_services())
        validation_results.append(self.validate_database_health())
        validation_results.append(self.validate_application_health())
        validation_results.append(self.validate_backup_systems())
        validation_results.append(self.validate_deployment_scripts())
        validation_results.append(self.validate_team_readiness())
        
        # Generate risk assessment
        risk_assessment = self.generate_risk_assessment()
        self.results['risk_assessment'] = risk_assessment
        
        # Determine overall status
        if all(validation_results):
            self.results['overall_status'] = 'READY'
        elif any(validation_results):
            self.results['overall_status'] = 'PARTIAL'
        else:
            self.results['overall_status'] = 'NOT_READY'
            
        return self.results['overall_status'] in ['READY', 'PARTIAL']
    
    def save_results(self):
        """Save validation results to file"""
        results_file = self.project_root / 'logs' / 'pre-deployment-validation.json'
        results_file.parent.mkdir(exist_ok=True)
        
        with open(results_file, 'w') as f:
            json.dump(self.results, f, indent=2)
            
        print(f"\nValidation results saved to: {results_file}")
    
    def print_summary(self):
        """Print validation summary"""
        print("\n" + "=" * 50)
        print("PRE-DEPLOYMENT VALIDATION SUMMARY")
        print("=" * 50)
        
        print(f"Overall Status: {self.results['overall_status']}")
        print(f"Errors: {len(self.results['errors'])}")
        print(f"Warnings: {len(self.results['warnings'])}")
        
        if self.results['errors']:
            print("\nCRITICAL ERRORS:")
            for error in self.results['errors']:
                print(f"  ❌ {error}")
                
        if self.results['warnings']:
            print("\nWARNINGS:")
            for warning in self.results['warnings']:
                print(f"  ⚠️  {warning}")
                
        risk = self.results.get('risk_assessment', {})
        print(f"\nRISK LEVEL: {risk.get('risk_level', 'UNKNOWN')}")
        print(f"RECOMMENDATION: {risk.get('recommendation', 'UNKNOWN')}")
        
        if risk.get('recommendation') == 'GO':
            print("\n✅ SYSTEM IS READY FOR DEPLOYMENT")
        elif risk.get('recommendation') == 'CAUTION':
            print("\n⚠️  PROCEED WITH CAUTION - REVIEW WARNINGS")
        else:
            print("\n❌ DO NOT DEPLOY - RESOLVE CRITICAL ISSUES FIRST")

def main():
    """Main validation function"""
    validator = PreDeploymentValidator()
    
    try:
        success = validator.run_all_validations()
        validator.save_results()
        validator.print_summary()
        
        # Exit with appropriate code
        if validator.results['overall_status'] == 'READY':
            sys.exit(0)
        elif validator.results['overall_status'] == 'PARTIAL':
            sys.exit(1)  # Warnings but may proceed
        else:
            sys.exit(2)  # Critical errors
            
    except KeyboardInterrupt:
        print("\n\nValidation interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\n\nValidation failed with unexpected error: {e}")
        sys.exit(3)

if __name__ == '__main__':
    main()