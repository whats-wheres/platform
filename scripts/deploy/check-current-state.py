#!/usr/bin/env python3
"""
Current State Analysis Script for Database Normalisation Deployment
References: scripts/deploy/pre-deployment-validation.py
           gis_data_platform/api/datasets/models/normalized_schema.py
Purpose: Check current database and application state before deployment
"""

import os
import sys
import json
import logging
import psycopg2
import requests
import subprocess
from datetime import datetime
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass, asdict
from psycopg2.extras import RealDictCursor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.environ.get('DEPLOY_LOG_DIR', 'logs/deployment') + '/current-state-analysis.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

@dataclass
class StateAnalysisResult:
    """State analysis result structure"""
    category: str
    status: str  # OK, WARNING, CRITICAL, ERROR
    message: str
    details: Dict[str, Any]
    timestamp: str = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now().isoformat()

class CurrentStateAnalyzer:
    """Analyzes current system state before deployment"""
    
    def __init__(self, post_deployment: bool = False):
        self.post_deployment = post_deployment
        self.db_connection = None
        self.project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.results = []
        self.api_base_url = os.getenv('API_BASE_URL', 'http://localhost:8000')
        
    def setup_database_connection(self):
        """Setup database connection for analysis"""
        try:
            db_url = os.getenv('DATABASE_URL')
            if not db_url:
                raise ValueError("DATABASE_URL environment variable not set")
                
            self.db_connection = psycopg2.connect(
                db_url,
                cursor_factory=RealDictCursor
            )
            logger.info("Database connection established for state analysis")
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
    
    def teardown_database_connection(self):
        """Close database connection"""
        if self.db_connection:
            self.db_connection.close()
            logger.info("Database connection closed")
    
    def add_result(self, category: str, status: str, message: str, details: Dict = None):
        """Add analysis result"""
        result = StateAnalysisResult(category, status, message, details or {})
        self.results.append(result)
        
        # Log result
        if status == "CRITICAL":
            logger.error(f"{category}: {message}")
        elif status == "WARNING":
            logger.warning(f"{category}: {message}")
        elif status == "ERROR":
            logger.error(f"{category}: {message}")
        else:
            logger.info(f"{category}: {message}")
    
    def analyze_database_state(self):
        """Analyze current database structure and content"""
        logger.info("Analyzing database state...")
        cursor = self.db_connection.cursor()
        
        try:
            # Check for legacy table
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name = 'datasets_dataset'
                )
            """)
            legacy_exists = cursor.fetchone()['exists']
            
            # Check for normalized tables
            normalized_tables = [
                'datasets_datasetcoverage',
                'datasets_datasetusage',
                'datasets_datasetmetadata',
                'datasets_datasetendpoint',
                'datasets_country',
                'datasets_datasetcountry',
                'datasets_classification',
                'datasets_datasetclassification',
                'datasets_theme',
                'datasets_format',
                'datasets_dataprovider',
                'datasets_dataset'
            ]
            
            existing_normalized = []
            for table_name in normalized_tables:
                cursor.execute("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_schema = 'public' 
                        AND table_name = %s
                    )
                """, (table_name,))
                
                if cursor.fetchone()['exists']:
                    existing_normalized.append(table_name)
            
            # Get record counts
            record_counts = {}
            
            if legacy_exists:
                cursor.execute("SELECT COUNT(*) as count FROM datasets_dataset")
                record_counts['legacy_datasets'] = cursor.fetchone()['count']
            
            for table in existing_normalized:
                cursor.execute(f"SELECT COUNT(*) as count FROM {table}")
                record_counts[table] = cursor.fetchone()['count']
            
            # Determine deployment state
            if not legacy_exists and len(existing_normalized) == 0:
                self.add_result(
                    "Database State", "CRITICAL",
                    "No dataset tables found - database may be corrupted",
                    {"legacy_exists": False, "normalized_count": 0}
                )
            elif legacy_exists and len(existing_normalized) == 0:
                self.add_result(
                    "Database State", "OK",
                    "Pre-deployment state: Legacy table exists, ready for normalization",
                    {"legacy_records": record_counts.get('legacy_datasets', 0), 
                     "deployment_ready": True}
                )
            elif legacy_exists and len(existing_normalized) == len(normalized_tables):
                self.add_result(
                    "Database State", "OK",
                    "Post-deployment state: Both legacy and normalized tables exist",
                    {"legacy_records": record_counts.get('legacy_datasets', 0),
                     "normalized_tables": len(existing_normalized),
                     "cleanup_pending": True}
                )
            elif not legacy_exists and len(existing_normalized) == len(normalized_tables):
                self.add_result(
                    "Database State", "OK",
                    "Post-cleanup state: Only normalized tables exist",
                    {"normalized_tables": len(existing_normalized),
                     "cleanup_complete": True}
                )
            else:
                self.add_result(
                    "Database State", "WARNING",
                    "Mixed state: Partial normalization detected",
                    {"legacy_exists": legacy_exists,
                     "normalized_count": len(existing_normalized),
                     "expected_normalized": len(normalized_tables)}
                )
            
            # Check data integrity
            if existing_normalized and 'datasets_dataset' in existing_normalized:
                cursor.execute("""
                    SELECT COUNT(*) as orphaned
                    FROM datasets_dataset nd
                    WHERE nd.geographic_coverage_id IS NULL
                    OR nd.temporal_coverage_id IS NULL
                    OR nd.access_rights_id IS NULL
                    OR nd.license_id IS NULL
                """)
                
                orphaned_count = cursor.fetchone()['orphaned']
                if orphaned_count > 0:
                    self.add_result(
                        "Data Integrity", "WARNING",
                        f"Found {orphaned_count} records with missing references",
                        {"orphaned_records": orphaned_count}
                    )
                else:
                    self.add_result(
                        "Data Integrity", "OK",
                        "All normalized records have proper references",
                        {"orphaned_records": 0}
                    )
                    
        except Exception as e:
            self.add_result(
                "Database State", "ERROR",
                f"Database analysis failed: {e}",
                {"error": str(e)}
            )
        finally:
            cursor.close()
    
    def analyze_migration_status(self):
        """Check Django migration status"""
        logger.info("Analyzing Django migration status...")
        
        try:
            # Change to the Django project directory
            api_dir = os.path.join(self.project_root, 'gis_data_platform', 'api')
            
            # Get migration status
            result = subprocess.run([
                'python', 'manage.py', 'showmigrations', '--plan'
            ], capture_output=True, text=True, cwd=api_dir)
            
            if result.returncode != 0:
                self.add_result(
                    "Migration Status", "ERROR",
                    "Failed to check migration status",
                    {"error": result.stderr}
                )
                return
            
            # Parse migration output
            migrations = result.stdout.split('\n')
            applied_migrations = [line for line in migrations if '[X]' in line]
            pending_migrations = [line for line in migrations if '[ ]' in line]
            
            # Look for specific normalization migration
            normalization_migration = None
            for migration in migrations:
                if 'create_normalized_schema' in migration.lower():
                    normalization_migration = migration
                    break
            
            if normalization_migration:
                if '[X]' in normalization_migration:
                    self.add_result(
                        "Migration Status", "OK",
                        "Normalization migration already applied",
                        {"normalization_applied": True}
                    )
                else:
                    self.add_result(
                        "Migration Status", "OK",
                        "Normalization migration pending - ready for deployment",
                        {"normalization_pending": True}
                    )
            else:
                self.add_result(
                    "Migration Status", "WARNING",
                    "Normalization migration not found",
                    {"migration_found": False}
                )
            
            if pending_migrations:
                self.add_result(
                    "Migration Status", "WARNING",
                    f"Found {len(pending_migrations)} pending migrations",
                    {"pending_count": len(pending_migrations)}
                )
            
        except Exception as e:
            self.add_result(
                "Migration Status", "ERROR",
                f"Migration analysis failed: {e}",
                {"error": str(e)}
            )
    
    def analyze_service_health(self):
        """Check Docker services and application health"""
        logger.info("Analyzing service health...")
        
        try:
            # Check Docker Compose services
            result = subprocess.run([
                'docker-compose', 'ps', '--format', 'json'
            ], capture_output=True, text=True, cwd=self.project_root)
            
            if result.returncode != 0:
                self.add_result(
                    "Service Health", "CRITICAL",
                    "Docker Compose not available or not running",
                    {"error": result.stderr}
                )
                return
            
            # Parse service status
            services = []
            for line in result.stdout.strip().split('\n'):
                if line.strip():
                    try:
                        service = json.loads(line)
                        services.append(service)
                    except json.JSONDecodeError:
                        continue
            
            healthy_services = []
            unhealthy_services = []
            
            for service in services:
                if service.get('State', '').lower() == 'up':
                    healthy_services.append(service.get('Service', 'unknown'))
                else:
                    unhealthy_services.append({
                        'name': service.get('Service', 'unknown'),
                        'state': service.get('State', 'unknown')
                    })
            
            if unhealthy_services:
                self.add_result(
                    "Service Health", "CRITICAL",
                    f"Found {len(unhealthy_services)} unhealthy services",
                    {
                        "healthy": healthy_services,
                        "unhealthy": unhealthy_services
                    }
                )
            else:
                self.add_result(
                    "Service Health", "OK",
                    f"All {len(healthy_services)} services are healthy",
                    {"healthy_services": healthy_services}
                )
                
        except Exception as e:
            self.add_result(
                "Service Health", "ERROR",
                f"Service health check failed: {e}",
                {"error": str(e)}
            )
    
    def analyze_data_integrity(self):
        """Validate current data integrity and consistency"""
        logger.info("Analyzing data integrity...")
        cursor = self.db_connection.cursor()
        
        try:
            # Check for duplicate records if legacy table exists
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name = 'datasets_dataset'
                )
            """)
            
            if cursor.fetchone()['exists']:
                # Check for potential data issues in legacy table
                cursor.execute("""
                    SELECT 
                        COUNT(*) as total_records,
                        COUNT(DISTINCT title) as unique_titles,
                        COUNT(*) - COUNT(title) as null_titles,
                        COUNT(*) - COUNT(description) as null_descriptions
                    FROM datasets_dataset
                """)
                
                stats = cursor.fetchone()
                
                issues = []
                if stats['null_titles'] > 0:
                    issues.append(f"{stats['null_titles']} records with null titles")
                if stats['null_descriptions'] > 0:
                    issues.append(f"{stats['null_descriptions']} records with null descriptions")
                
                duplicate_ratio = 1 - (stats['unique_titles'] / stats['total_records']) if stats['total_records'] > 0 else 0
                if duplicate_ratio > 0.1:  # More than 10% duplicates
                    issues.append(f"High duplicate ratio: {duplicate_ratio:.1%}")
                
                if issues:
                    self.add_result(
                        "Data Integrity", "WARNING",
                        f"Data quality issues detected: {'; '.join(issues)}",
                        {"total_records": stats['total_records'], "issues": issues}
                    )
                else:
                    self.add_result(
                        "Data Integrity", "OK",
                        f"Data quality good: {stats['total_records']} records analyzed",
                        {"total_records": stats['total_records']}
                    )
            
            # Check normalized tables if they exist
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name = 'datasets_dataset'
                )
            """)
            
            if cursor.fetchone()['exists']:
                # Check referential integrity
                cursor.execute("""
                    SELECT 
                        COUNT(*) as total_normalized,
                        COUNT(geographic_coverage_id) as with_geography,
                        COUNT(temporal_coverage_id) as with_temporal,
                        COUNT(access_rights_id) as with_access,
                        COUNT(license_id) as with_license
                    FROM datasets_dataset
                """)
                
                integrity_stats = cursor.fetchone()
                
                if (integrity_stats['with_geography'] == integrity_stats['total_normalized'] and
                    integrity_stats['with_temporal'] == integrity_stats['total_normalized'] and
                    integrity_stats['with_access'] == integrity_stats['total_normalized'] and
                    integrity_stats['with_license'] == integrity_stats['total_normalized']):
                    
                    self.add_result(
                        "Referential Integrity", "OK",
                        f"All {integrity_stats['total_normalized']} normalized records have complete references",
                        dict(integrity_stats)
                    )
                else:
                    self.add_result(
                        "Referential Integrity", "CRITICAL",
                        "Referential integrity violations detected",
                        dict(integrity_stats)
                    )
                    
        except Exception as e:
            self.add_result(
                "Data Integrity", "ERROR",
                f"Data integrity analysis failed: {e}",
                {"error": str(e)}
            )
        finally:
            cursor.close()
    
    def analyze_performance_baseline(self):
        """Establish performance baselines for comparison"""
        logger.info("Analyzing performance baseline...")
        cursor = self.db_connection.cursor()
        
        try:
            performance_metrics = {}
            
            # Test basic query performance
            import time
            
            # Legacy table query if exists
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name = 'datasets_dataset'
                )
            """)
            
            if cursor.fetchone()['exists']:
                start_time = time.time()
                cursor.execute("SELECT COUNT(*) FROM datasets_dataset WHERE title ILIKE '%geospatial%'")
                legacy_search_time = (time.time() - start_time) * 1000
                performance_metrics['legacy_search_ms'] = legacy_search_time
                
                start_time = time.time()
                cursor.execute("SELECT COUNT(*) FROM datasets_dataset LIMIT 1000")
                legacy_count_time = (time.time() - start_time) * 1000
                performance_metrics['legacy_count_ms'] = legacy_count_time
            
            # Normalized query if exists
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name = 'datasets_dataset'
                )
            """)
            
            if cursor.fetchone()['exists']:
                start_time = time.time()
                cursor.execute("""
                    SELECT COUNT(*) 
                    FROM datasets_dataset nd
                    LEFT JOIN datasets_datasetcoverage dc ON nd.id = dc.dataset_id
                    WHERE nd.title ILIKE '%geospatial%'
                """)
                normalized_search_time = (time.time() - start_time) * 1000
                performance_metrics['normalized_search_ms'] = normalized_search_time
            
            # Database size
            cursor.execute("""
                SELECT pg_size_pretty(pg_database_size(current_database())) as size,
                       pg_database_size(current_database()) as size_bytes
            """)
            db_size = cursor.fetchone()
            performance_metrics['database_size_mb'] = db_size['size_bytes'] / 1024 / 1024
            
            # Connection count
            cursor.execute("SELECT COUNT(*) as connections FROM pg_stat_activity")
            performance_metrics['active_connections'] = cursor.fetchone()['connections']
            
            self.add_result(
                "Performance Baseline", "OK",
                "Performance baseline established",
                performance_metrics
            )
            
        except Exception as e:
            self.add_result(
                "Performance Baseline", "WARNING",
                f"Performance baseline analysis failed: {e}",
                {"error": str(e)}
            )
        finally:
            cursor.close()
    
    def analyze_backup_verification(self):
        """Verify backup systems are functional"""
        logger.info("Analyzing backup system...")
        
        try:
            backup_script = os.path.join(self.project_root, 'scripts', 'backup_database.sh')
            
            if os.path.exists(backup_script):
                # Test backup script
                result = subprocess.run([
                    'bash', backup_script, '--test-only'
                ], capture_output=True, text=True)
                
                if result.returncode == 0:
                    self.add_result(
                        "Backup System", "OK",
                        "Backup system is functional",
                        {"test_passed": True}
                    )
                else:
                    self.add_result(
                        "Backup System", "WARNING",
                        "Backup system test failed",
                        {"error": result.stderr}
                    )
            else:
                self.add_result(
                    "Backup System", "WARNING",
                    "Backup script not found",
                    {"script_path": backup_script}
                )
                
        except Exception as e:
            self.add_result(
                "Backup System", "ERROR",
                f"Backup verification failed: {e}",
                {"error": str(e)}
            )
    
    def analyze_resource_assessment(self):
        """Check available disk space, memory, and CPU"""
        logger.info("Analyzing system resources...")
        
        try:
            import shutil
            import psutil
            
            # Disk space
            total, used, free = shutil.disk_usage('/')
            free_gb = free / (1024 ** 3)
            used_percent = (used / total) * 100
            
            if free_gb < 10:  # Less than 10GB free
                self.add_result(
                    "Disk Space", "CRITICAL",
                    f"Low disk space: {free_gb:.1f}GB free",
                    {"free_gb": free_gb, "used_percent": used_percent}
                )
            elif free_gb < 50:  # Less than 50GB free
                self.add_result(
                    "Disk Space", "WARNING",
                    f"Limited disk space: {free_gb:.1f}GB free",
                    {"free_gb": free_gb, "used_percent": used_percent}
                )
            else:
                self.add_result(
                    "Disk Space", "OK",
                    f"Adequate disk space: {free_gb:.1f}GB free",
                    {"free_gb": free_gb, "used_percent": used_percent}
                )
            
            # Memory
            memory = psutil.virtual_memory()
            if memory.percent > 90:
                self.add_result(
                    "Memory Usage", "CRITICAL",
                    f"High memory usage: {memory.percent:.1f}%",
                    {"memory_percent": memory.percent, "available_gb": memory.available / (1024 ** 3)}
                )
            elif memory.percent > 80:
                self.add_result(
                    "Memory Usage", "WARNING",
                    f"Elevated memory usage: {memory.percent:.1f}%",
                    {"memory_percent": memory.percent, "available_gb": memory.available / (1024 ** 3)}
                )
            else:
                self.add_result(
                    "Memory Usage", "OK",
                    f"Memory usage acceptable: {memory.percent:.1f}%",
                    {"memory_percent": memory.percent, "available_gb": memory.available / (1024 ** 3)}
                )
            
            # CPU
            cpu_percent = psutil.cpu_percent(interval=1)
            if cpu_percent > 90:
                self.add_result(
                    "CPU Usage", "WARNING",
                    f"High CPU usage: {cpu_percent:.1f}%",
                    {"cpu_percent": cpu_percent}
                )
            else:
                self.add_result(
                    "CPU Usage", "OK",
                    f"CPU usage acceptable: {cpu_percent:.1f}%",
                    {"cpu_percent": cpu_percent}
                )
                
        except Exception as e:
            self.add_result(
                "Resource Assessment", "ERROR",
                f"Resource analysis failed: {e}",
                {"error": str(e)}
            )
    
    def analyze_dependency_check(self):
        """Verify all required dependencies and extensions"""
        logger.info("Analyzing dependencies...")
        cursor = self.db_connection.cursor()
        
        try:
            # Check PostgreSQL extensions
            cursor.execute("""
                SELECT extname, extversion 
                FROM pg_extension 
                WHERE extname IN ('postgis', 'pg_stat_statements', 'btree_gin')
            """)
            
            extensions = {row['extname']: row['extversion'] for row in cursor.fetchall()}
            
            required_extensions = ['postgis']
            missing_extensions = [ext for ext in required_extensions if ext not in extensions]
            
            if missing_extensions:
                self.add_result(
                    "Database Extensions", "CRITICAL",
                    f"Missing required extensions: {missing_extensions}",
                    {"installed": list(extensions.keys()), "missing": missing_extensions}
                )
            else:
                self.add_result(
                    "Database Extensions", "OK",
                    "All required database extensions installed",
                    {"extensions": extensions}
                )
            
            # Check Python dependencies
            try:
                import django
                import psycopg2
                import requests
                
                self.add_result(
                    "Python Dependencies", "OK",
                    "Core Python dependencies available",
                    {
                        "django": django.get_version(),
                        "psycopg2": psycopg2.__version__,
                        "requests": requests.__version__
                    }
                )
            except ImportError as e:
                self.add_result(
                    "Python Dependencies", "CRITICAL",
                    f"Missing Python dependencies: {e}",
                    {"error": str(e)}
                )
                
        except Exception as e:
            self.add_result(
                "Dependencies", "ERROR",
                f"Dependency check failed: {e}",
                {"error": str(e)}
            )
        finally:
            cursor.close()
    
    def generate_risk_assessment(self):
        """Generate risk assessment for deployment"""
        logger.info("Generating risk assessment...")
        
        critical_issues = [r for r in self.results if r.status == "CRITICAL"]
        warning_issues = [r for r in self.results if r.status == "WARNING"]
        error_issues = [r for r in self.results if r.status == "ERROR"]
        
        risk_level = "LOW"
        risk_factors = []
        
        if critical_issues:
            risk_level = "HIGH"
            risk_factors.extend([f"Critical: {issue.message}" for issue in critical_issues])
        
        if len(warning_issues) > 3:
            risk_level = "MEDIUM" if risk_level == "LOW" else risk_level
            risk_factors.append(f"Multiple warnings: {len(warning_issues)} issues")
        
        if error_issues:
            risk_level = "MEDIUM" if risk_level == "LOW" else risk_level
            risk_factors.extend([f"Error: {issue.message}" for issue in error_issues])
        
        recommendations = []
        
        if risk_level == "HIGH":
            recommendations.append("STOP: Resolve critical issues before deployment")
            recommendations.append("Consider postponing deployment until issues are resolved")
        elif risk_level == "MEDIUM":
            recommendations.append("CAUTION: Review warnings and errors carefully")
            recommendations.append("Consider additional testing and validation")
        else:
            recommendations.append("PROCEED: System appears ready for deployment")
        
        self.add_result(
            "Risk Assessment", "OK" if risk_level == "LOW" else "WARNING",
            f"Overall risk level: {risk_level}",
            {
                "risk_level": risk_level,
                "risk_factors": risk_factors,
                "recommendations": recommendations,
                "critical_count": len(critical_issues),
                "warning_count": len(warning_issues),
                "error_count": len(error_issues)
            }
        )
    
    def generate_readiness_report(self):
        """Generate comprehensive readiness report"""
        logger.info("Generating readiness report...")
        
        # Calculate overall status
        critical_count = len([r for r in self.results if r.status == "CRITICAL"])
        error_count = len([r for r in self.results if r.status == "ERROR"])
        warning_count = len([r for r in self.results if r.status == "WARNING"])
        ok_count = len([r for r in self.results if r.status == "OK"])
        
        overall_status = "READY"
        if critical_count > 0:
            overall_status = "NOT_READY"
        elif error_count > 0 or warning_count > 3:
            overall_status = "READY_WITH_CAUTION"
        
        # Generate report
        report = {
            "analysis_timestamp": datetime.now().isoformat(),
            "post_deployment_analysis": self.post_deployment,
            "overall_status": overall_status,
            "summary": {
                "total_checks": len(self.results),
                "ok": ok_count,
                "warnings": warning_count,
                "errors": error_count,
                "critical": critical_count
            },
            "results": [asdict(result) for result in self.results]
        }
        
        # Save report
        report_file = f"{os.environ.get('DEPLOY_LOG_DIR', '/var/log/deployment')}/state-analysis-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
        os.makedirs(os.path.dirname(report_file), exist_ok=True)
        
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"Readiness report saved: {report_file}")
        return report
    
    def run_analysis(self):
        """Run complete current state analysis"""
        logger.info("Starting current state analysis...")
        
        # Setup database connection
        self.setup_database_connection()
        
        try:
            # Run all analysis modules
            self.analyze_database_state()
            self.analyze_migration_status()
            self.analyze_service_health()
            self.analyze_data_integrity()
            self.analyze_performance_baseline()
            self.analyze_backup_verification()
            self.analyze_resource_assessment()
            self.analyze_dependency_check()
            self.generate_risk_assessment()
            
        finally:
            self.teardown_database_connection()
        
        # Generate final report
        report = self.generate_readiness_report()
        
        # Print summary
        self.print_summary(report)
        
        return report
    
    def print_summary(self, report):
        """Print analysis summary"""
        print("\n" + "="*80)
        print("CURRENT STATE ANALYSIS SUMMARY")
        print("="*80)
        print(f"Overall Status: {report['overall_status']}")
        print(f"Analysis Type: {'Post-Deployment' if self.post_deployment else 'Pre-Deployment'}")
        print(f"Timestamp: {report['analysis_timestamp']}")
        print()
        
        # Print summary statistics
        summary = report['summary']
        print("Results Summary:")
        print(f"  ✓ OK:       {summary['ok']:2}")
        print(f"  ⚠ WARNING: {summary['warnings']:2}")
        print(f"  ✗ ERROR:   {summary['errors']:2}")
        print(f"  ⛔ CRITICAL:{summary['critical']:2}")
        print(f"  📊 TOTAL:   {summary['total_checks']:2}")
        print()
        
        # Print key issues
        critical_results = [r for r in self.results if r.status == "CRITICAL"]
        if critical_results:
            print("CRITICAL ISSUES:")
            for result in critical_results:
                print(f"  • {result.category}: {result.message}")
            print()
        
        warning_results = [r for r in self.results if r.status == "WARNING"]
        if warning_results:
            print("WARNINGS:")
            for result in warning_results[:5]:  # Show first 5
                print(f"  • {result.category}: {result.message}")
            if len(warning_results) > 5:
                print(f"  ... and {len(warning_results) - 5} more warnings")
            print()
        
        # Print recommendations
        risk_result = next((r for r in self.results if r.category == "Risk Assessment"), None)
        if risk_result and risk_result.details.get('recommendations'):
            print("RECOMMENDATIONS:")
            for rec in risk_result.details['recommendations']:
                print(f"  • {rec}")
            print()
        
        print("="*80)

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Current State Analysis for Database Normalisation')
    parser.add_argument('--post-deployment', action='store_true',
                       help='Run post-deployment analysis instead of pre-deployment')
    parser.add_argument('--output', help='Output file for detailed report')
    
    args = parser.parse_args()
    
    try:
        analyzer = CurrentStateAnalyzer(args.post_deployment)
        report = analyzer.run_analysis()
        
        # Save to custom output file if specified
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(report, f, indent=2)
            print(f"\nDetailed report saved to: {args.output}")
        
        # Exit with appropriate code
        if report['overall_status'] == "NOT_READY":
            sys.exit(1)
        elif report['overall_status'] == "READY_WITH_CAUTION":
            sys.exit(2)
        else:
            sys.exit(0)
            
    except Exception as e:
        logger.error(f"State analysis failed: {e}")
        sys.exit(3)

if __name__ == '__main__':
    main()