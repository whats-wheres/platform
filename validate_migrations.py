#!/usr/bin/env python
"""
Django Migration Validation and Health Check Script

This script validates migration state and ensures database consistency
before deployment operations.

Usage:
    python validate_migrations.py [--check-only] [--verbose]
"""

import subprocess
import sys
import os
import argparse
from pathlib import Path

def run_command(command, capture_output=True):
    """Run a shell command and return the result."""
    try:
        result = subprocess.run(
            command, 
            shell=True, 
            capture_output=capture_output, 
            text=True,
            cwd=Path(__file__).parent / 'api'
        )
        return result
    except Exception as e:
        print(f"❌ Error running command '{command}': {e}")
        return None

def check_unapplied_migrations():
    """Check for any unapplied migrations."""
    print("Checking for unapplied migrations...")
    result = run_command("python manage.py migrate --check")
    
    if result and result.returncode == 0:
        print("All migrations are applied")
        return True
    else:
        print("Unapplied migrations detected!")
        if result:
            print(f"Output: {result.stdout}")
            print(f"Error: {result.stderr}")
        return False

def check_migration_consistency():
    """Check migration dependency consistency."""
    print("Checking migration consistency...")
    result = run_command("python manage.py showmigrations --plan")
    
    if result and result.returncode == 0:
        print("Migration dependencies are consistent")
        return True
    else:
        print("Migration consistency issues detected!")
        return False

def check_database_connection():
    """Test database connectivity."""
    print("Testing database connection...")
    result = run_command("python manage.py check --database default")
    
    if result and result.returncode == 0:
        print("Database connection successful")
        return True
    else:
        print("Database connection failed!")
        return False

def show_migration_status(verbose=False):
    """Display current migration status."""
    print("Current migration status:")
    command = "python manage.py showmigrations"
    if verbose:
        command += " --verbosity=2"
    
    result = run_command(command, capture_output=False)
    return result and result.returncode == 0

def validate_migration_files():
    """Validate migration file structure."""
    print("Validating migration files...")
    api_path = Path(__file__).parent / 'api'
    migration_issues = []
    
    # Find all migration directories
    for migration_dir in api_path.rglob('migrations'):
        if migration_dir.is_dir() and '__pycache__' not in str(migration_dir):
            # Check for Python files
            migration_files = list(migration_dir.glob('*.py'))
            migration_files = [f for f in migration_files if f.name != '__init__.py']
            
            for migration_file in migration_files:
                # Check if file is empty or has minimal content
                content = migration_file.read_text()
                if len(content.strip()) < 100:  # Very basic check
                    migration_issues.append(f"WARNING: Suspiciously small migration: {migration_file.relative_to(api_path)}")
                
                # Check for descriptive names
                if migration_file.stem.startswith('0') and 'auto_' in migration_file.stem:
                    migration_issues.append(f"SUGGESTION: Consider renaming: {migration_file.relative_to(api_path)}")
    
    if migration_issues:
        print("Migration file issues found:")
        for issue in migration_issues:
            print(f"  {issue}")
    else:
        print("Migration files look good")
    
    return len(migration_issues) == 0

def main():
    parser = argparse.ArgumentParser(description='Validate Django migrations')
    parser.add_argument('--check-only', action='store_true', 
                       help='Only check migration status, don\'t show details')
    parser.add_argument('--verbose', action='store_true',
                       help='Show verbose output')
    
    args = parser.parse_args()
    
    print("Django Migration Validation Starting...")
    print("=" * 50)
    
    checks = [
        check_database_connection(),
        check_unapplied_migrations(),
        check_migration_consistency(),
        validate_migration_files(),
    ]
    
    if not args.check_only:
        show_migration_status(args.verbose)
    
    print("\n" + "=" * 50)
    
    if all(checks):
        print("All migration checks passed!")
        return 0
    else:
        print("Some migration checks failed!")
        print("Review the issues above before proceeding with deployment")
        return 1

if __name__ == "__main__":
    sys.exit(main())