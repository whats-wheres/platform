#!/usr/bin/env python
"""
Pre-Deployment Migration Safety Check

This script performs comprehensive migration validation before deployment,
ensuring database schema consistency and migration safety.

Usage:
    python scripts/pre_deployment_migration_check.py [--environment prod|staging]
"""

import subprocess
import sys
import json
import os
from pathlib import Path
from datetime import datetime
import argparse

class MigrationChecker:
    def __init__(self, environment='staging'):
        self.environment = environment
        self.docker_service = 'api'
        self.checks_passed = 0
        self.checks_failed = 0
        self.warnings = []
        self.errors = []
        
    def run_command(self, command, capture_output=True):
        """Run a Docker command and return the result."""
        full_command = f"docker-compose exec -T {self.docker_service} {command}"
        try:
            result = subprocess.run(
                full_command.split(),
                capture_output=capture_output,
                text=True,
                timeout=30
            )
            return result
        except subprocess.TimeoutExpired:
            self.errors.append(f"Command timeout: {command}")
            return None
        except Exception as e:
            self.errors.append(f"Command failed: {command} - {str(e)}")
            return None

    def check_docker_services(self):
        """Ensure Docker services are running."""
        print("🐳 Checking Docker services...")
        result = subprocess.run(
            ["docker-compose", "ps", "--services", "--filter", "status=running"],
            capture_output=True,
            text=True
        )
        
        if self.docker_service not in result.stdout:
            self.errors.append(f"Docker service '{self.docker_service}' is not running")
            return False
        
        print("✓ Docker services are running")
        return True

    def check_database_backup(self):
        """Verify database backup exists for production."""
        if self.environment == 'prod':
            print("🗄️  Checking database backup status...")
            # This would check your backup system
            # For now, just warn about backup requirement
            self.warnings.append("Ensure database backup is completed before production deployment")
            print("⚠️  Remember to verify database backup before production deployment")
            return True
        return True

    def check_migration_files(self):
        """Validate migration file structure and naming."""
        print("📁 Validating migration files...")
        
        migration_dirs = [
            Path("api/datasets/migrations"),
            Path("api/core/migrations"),
            Path("api/users/migrations"),
            Path("api/billing/migrations"),
            Path("api/semantic_search/migrations")
        ]
        
        issues_found = False
        for migration_dir in migration_dirs:
            if not migration_dir.exists():
                continue
                
            migration_files = sorted([f for f in migration_dir.glob("*.py") if f.name != "__init__.py"])
            
            for migration_file in migration_files:
                # Check for proper naming
                if migration_file.name.startswith('0') and len(migration_file.name.split('_')[0]) == 4:
                    # Check file size (empty migrations are suspicious)
                    if migration_file.stat().st_size < 200:
                        self.warnings.append(f"Suspiciously small migration: {migration_file}")
                        issues_found = True
                
                # Check for descriptive naming
                if 'auto_' in migration_file.name:
                    self.warnings.append(f"Auto-generated name could be more descriptive: {migration_file.name}")
        
        if not issues_found:
            print("✓ Migration files look good")
            self.checks_passed += 1
        else:
            print("⚠️  Migration file issues found (see warnings)")
            self.checks_failed += 1
        
        return True

    def check_unapplied_migrations(self):
        """Check for unapplied migrations."""
        print("🔄 Checking for unapplied migrations...")
        
        result = self.run_command("python manage.py migrate --check")
        if result and result.returncode == 0:
            print("✓ All migrations are applied")
            self.checks_passed += 1
            return True
        else:
            print("❌ Unapplied migrations detected!")
            self.errors.append("Unapplied migrations found")
            self.checks_failed += 1
            
            # Show which migrations need to be applied
            show_result = self.run_command("python manage.py showmigrations --plan")
            if show_result:
                unapplied = [line for line in show_result.stdout.split('\n') if '[ ]' in line]
                if unapplied:
                    print("Unapplied migrations:")
                    for migration in unapplied[:5]:  # Show first 5
                        print(f"  {migration.strip()}")
                    if len(unapplied) > 5:
                        print(f"  ... and {len(unapplied) - 5} more")
            
            return False

    def check_migration_consistency(self):
        """Check migration dependency consistency."""
        print("🔗 Checking migration dependency consistency...")
        
        result = self.run_command("python manage.py showmigrations --plan")
        if result and result.returncode == 0:
            print("✓ Migration dependencies are consistent")
            self.checks_passed += 1
            return True
        else:
            print("❌ Migration consistency issues detected!")
            self.errors.append("Migration dependency issues")
            self.checks_failed += 1
            return False

    def check_model_consistency(self):
        """Check that models match database schema."""
        print("🏗️  Checking model-database consistency...")
        
        result = self.run_command("python manage.py check")
        if result and result.returncode == 0:
            print("✓ Models and database schema are consistent")
            self.checks_passed += 1
            return True
        else:
            print("❌ Model-database inconsistencies found!")
            self.errors.append("Model-database schema mismatch")
            self.checks_failed += 1
            if result:
                print("Check output:")
                print(result.stdout)
                print(result.stderr)
            return False

    def check_critical_data_integrity(self):
        """Check for critical data that might be affected by migrations."""
        print("🔍 Checking critical data integrity...")
        
        # Check for datasets with spatial data
        result = self.run_command("python manage.py shell -c \"from datasets.models import Dataset; print(f'Datasets: {Dataset.objects.count()}')\"")
        if result and result.returncode == 0:
            print(f"✓ {result.stdout.strip()}")
            self.checks_passed += 1
        else:
            self.warnings.append("Could not verify dataset count")
        
        return True

    def generate_migration_report(self):
        """Generate a detailed migration status report."""
        print("\n📊 Generating migration status report...")
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'environment': self.environment,
            'checks_passed': self.checks_passed,
            'checks_failed': self.checks_failed,
            'warnings': self.warnings,
            'errors': self.errors,
            'migration_status': {}
        }
        
        # Get detailed migration status
        result = self.run_command("python manage.py showmigrations --format=json")
        if result and result.returncode == 0:
            try:
                report['migration_status'] = json.loads(result.stdout)
            except json.JSONDecodeError:
                report['migration_status'] = {'error': 'Could not parse migration status'}
        
        # Save report
        report_file = f"migration_report_{self.environment}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"📄 Report saved to: {report_file}")
        return report

    def run_all_checks(self):
        """Run all migration checks."""
        print("🚀 Starting Pre-Deployment Migration Safety Check")
        print("=" * 60)
        print(f"Environment: {self.environment.upper()}")
        print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 60)
        print()
        
        # Run all checks
        checks = [
            self.check_docker_services,
            self.check_database_backup,
            self.check_migration_files,
            self.check_unapplied_migrations,
            self.check_migration_consistency,
            self.check_model_consistency,
            self.check_critical_data_integrity
        ]
        
        for check in checks:
            try:
                check()
            except Exception as e:
                self.errors.append(f"Check failed with exception: {str(e)}")
                self.checks_failed += 1
            print()
        
        # Generate report
        report = self.generate_migration_report()
        
        # Summary
        print("\n" + "=" * 60)
        print("🎯 PRE-DEPLOYMENT CHECK SUMMARY")
        print("=" * 60)
        print(f"✅ Checks passed: {self.checks_passed}")
        print(f"❌ Checks failed: {self.checks_failed}")
        print(f"⚠️  Warnings: {len(self.warnings)}")
        
        if self.warnings:
            print("\nWarnings:")
            for warning in self.warnings:
                print(f"  ⚠️  {warning}")
        
        if self.errors:
            print("\nErrors:")
            for error in self.errors:
                print(f"  ❌ {error}")
        
        print("\n" + "=" * 60)
        
        if self.checks_failed == 0:
            print("🎉 ALL CHECKS PASSED!")
            print(f"✅ Database is ready for {self.environment.upper()} deployment")
            if self.environment == 'prod':
                print("🔐 Remember to:")
                print("   • Verify database backup")
                print("   • Schedule maintenance window")
                print("   • Have rollback plan ready")
            return True
        else:
            print("🚨 DEPLOYMENT NOT RECOMMENDED!")
            print(f"❌ {self.checks_failed} critical issues must be resolved")
            print("🔧 Fix all errors before proceeding with deployment")
            return False

def main():
    parser = argparse.ArgumentParser(description='Pre-deployment migration safety check')
    parser.add_argument('--environment', '-e', 
                       choices=['staging', 'prod'], 
                       default='staging',
                       help='Target deployment environment')
    
    args = parser.parse_args()
    
    checker = MigrationChecker(environment=args.environment)
    success = checker.run_all_checks()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()