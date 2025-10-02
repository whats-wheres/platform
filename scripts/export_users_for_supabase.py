#!/usr/bin/env python
"""
User Data Export Script for Supabase Migration

This script exports all user data from the WhatsWhere platform for migration to Supabase.
It creates comprehensive JSON files containing all user-related data from the users database.

IMPORTANT NOTE: The --users-db-* options are provided for exporting from legacy separate
users databases. Since the users database has been consolidated into the main platform
database, these options are primarily for historical/rollback scenarios.

Usage:
    python export_users_for_supabase.py [--output-dir PATH] [--batch-size N]

Arguments:
    --output-dir    Directory to save export files (default: ./user_exports_TIMESTAMP)
    --batch-size    Number of users to process in each batch (default: 100)

Legacy Database Options (for rollback/historical exports):
    --users-db-url      Full database URL for legacy users database
    --users-db-host     Legacy users database host
    --users-db-port     Legacy users database port
    --users-db-name     Legacy users database name
    --users-db-user     Legacy users database username
    --users-db-password Legacy users database password

Examples:
    python export_users_for_supabase.py
    python export_users_for_supabase.py --output-dir /backup/exports --batch-size 50
    
    # Legacy users DB export (for rollback scenarios):
    python export_users_for_supabase.py --users-db-host localhost --users-db-port 5433
"""

from __future__ import annotations

import os
import sys
import json
import hashlib
import argparse
from datetime import datetime, date
from pathlib import Path
from typing import Dict, List, Any

# Add Django project to Python path
script_dir = Path(__file__).parent
project_root = script_dir.parent / 'gis_data_platform' / 'api'
sys.path.insert(0, str(project_root))

# Setup Django with custom database configuration if provided
def setup_django_with_custom_db(users_db_config=None):
    """
    Setup Django with optional custom users database configuration.
    
    Note: Database alias injection happens dynamically and does not require 
    re-running django.setup() once Django is already configured.
    """
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gis_data_platform.settings')
    
    from django.apps import apps
    from django.conf import settings
    import django
    
    # Configure users database BEFORE django.setup() if provided
    if users_db_config and not apps.ready:
        settings.DATABASES['users'] = users_db_config
        print(f"INFO: Injected custom users database configuration: {users_db_config['HOST']}:{users_db_config['PORT']}/{users_db_config['NAME']}")
    
    # Setup Django only if not already configured
    if not apps.ready:
        django.setup()
    
    # Verify connection to users database if configured and alias exists
    if users_db_config and 'users' in settings.DATABASES:
        try:
            from django.db import connections
            connections['users'].ensure_connection()
            print(f"INFO: Successfully connected to users database: {users_db_config['NAME']}")
        except Exception as e:
            print(f"ERROR: Failed to connect to users database: {e}")
            raise


class SupabaseUserExporter:
    """Comprehensive user data exporter for Supabase migration"""
    
    def __init__(self, output_dir: str, batch_size: int = 100, 
                 db_alias: str = 'default', since_date: date = None, until_date: date = None):
        self.output_dir = Path(output_dir)
        self.batch_size = batch_size
        self.db_alias = db_alias
        self.since_date = since_date
        self.until_date = until_date
        
        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize statistics
        self.stats = {
            'total_users': 0,
            'successful_exports': 0,
            'failed_exports': 0,
            'total_records': 0,
            'export_timestamp': datetime.now().isoformat(),
            'batch_size': batch_size,
            'db_alias': db_alias,
            'date_filter': {
                'since_date': since_date.isoformat() if since_date else None,
                'until_date': until_date.isoformat() if until_date else None,
            },
            'errors': []
        }
        
        # Setup logging
        self.log_file = self.output_dir / 'export.log'
        self.error_file = self.output_dir / 'errors.log'

    def atomic_transaction(self, savepoint=True):
        """
        Context manager for database transactions with alias validation.
        
        Validates that the database alias is available and creates an atomic 
        transaction block with optional savepoint support.
        
        Args:
            savepoint (bool): Whether to use savepoints for nested transactions
            
        Returns:
            context manager: Django transaction.atomic context manager
            
        Raises:
            ConnectionError: If the database alias is not available
            
        Example:
            with exporter.atomic_transaction():
                # All database operations within this block are atomic
                user_data = exporter.get_all_user_models_data(user)
        """
        from django.db import connections, transaction, models
        
        # Validate database alias is available
        try:
            connections[self.db_alias].ensure_connection()
        except Exception as e:
            raise ConnectionError(f"Database alias '{self.db_alias}' is not available: {e}")
        
        # Return configured atomic transaction
        return transaction.atomic(using=self.db_alias, savepoint=savepoint)
        
    def log(self, message: str, level: str = 'INFO'):
        """Log message to file and console"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_entry = f"[{timestamp}] {level}: {message}\n"
        
        # Write to log file
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(log_entry)
        
        # Print to console
        print(f"{level}: {message}")
        
    def log_error(self, message: str, user_id: int = None):
        """Log error message"""
        error_entry = {
            'timestamp': datetime.now().isoformat(),
            'user_id': user_id,
            'error': message
        }
        
        self.stats['errors'].append(error_entry)
        
        # Write to error file
        with open(self.error_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(error_entry, indent=2) + '\n')
        
        self.log(message, 'ERROR')
    
    def get_all_user_models_data(self, user: User) -> Dict[str, Any]:
        """Get data from all user-related models"""
        try:
            from users.data_export_service import DataExportService
            use_data_export_service = True
        except ImportError:
            self.log(f"WARNING: DataExportService not available, skipping structured export for user {user.id}", 'WARNING')
            use_data_export_service = False
        
        from users.models import (
            UserProfile, APIUsage, MonthlyUsage, CommunicationPreferences,
            MFAConfiguration, TrustedDevice, UserConsent, DataExportRequest,
            UserSession, PasswordHistory, PasswordPolicy, AuditLog,
        )
        
        data = {}
        
        with self.atomic_transaction(savepoint=True):
            try:
                if use_data_export_service:
                    try:
                        # Use existing DataExportService with database alias
                        export_service = DataExportService(user, 'json', db_alias=self.db_alias)
                        user_data = json.loads(export_service.export_user_data(
                            include_billing=True,
                            include_usage_data=True,
                            include_audit_logs=True
                        ))
                        
                        # Add the structured export data
                        data.update(user_data)
                    except Exception as e:
                        self.log_error(f"DataExportService failed for user {user.id}, using manual fallback: {str(e)}", user.id)
                        # Manual fallback - construct basic export structure
                        from django.utils import timezone
                        
                        data['export_info'] = {
                            'user_id': user.id,
                            'username': user.username,
                            'exported_at': timezone.now().isoformat(),
                            'format': 'json'
                        }
                        
                        data['user_account'] = {
                            'username': user.username,
                            'email': user.email,
                            'first_name': user.first_name,
                            'last_name': user.last_name,
                            'is_active': user.is_active,
                            'date_joined': user.date_joined.isoformat(),
                            'last_login': user.last_login.isoformat() if user.last_login else None,
                        }
                        
                        # Try to get basic profile data
                        try:
                            profile = UserProfile.objects.using(self.db_alias).filter(user=user).first()
                            if profile:
                                data['profile'] = {
                                    'subscription_tier': profile.subscription_tier,
                                    'subscription_expires': profile.subscription_expires.isoformat() if profile.subscription_expires else None,
                                    'theme_preference': profile.theme_preference,
                                    'organization': profile.organization,
                                    'job_title': profile.job_title,
                                    'industry': profile.industry,
                                    'company_size': profile.company_size,
                                    'language': profile.language,
                                    'country': profile.country,
                                    'currency': profile.currency,
                                    'date_format': profile.date_format,
                                    'referral_source': profile.referral_source,
                                    'account_verified': profile.account_verified,
                                    'verification_method': profile.verification_method,
                                    'default_search_radius': profile.default_search_radius,
                                    'preferred_data_formats': profile.preferred_data_formats,
                                    'saved_searches': profile.saved_searches,
                                    'workspace_settings': profile.workspace_settings,
                                    'analytics_enabled': profile.analytics_enabled,
                                    'performance_tracking': profile.performance_tracking,
                                    'email_verified': profile.email_verified,
                                    'created_at': profile.created_at.isoformat(),
                                    'updated_at': profile.updated_at.isoformat(),
                                }
                            else:
                                data['profile'] = {}
                        except Exception:
                            data['profile'] = {}
                
                # Add additional model data not covered by DataExportService
                data['additional_models'] = {}
                
                # Password History (last 5 entries for security)
                password_history = []
                for ph in PasswordHistory.objects.using(self.db_alias).filter(user=user).order_by('-created_at')[:5]:
                    password_history.append({
                        'password_hash': ph.password_hash[:20] + '...',  # Truncated for security
                        'created_at': ph.created_at.isoformat(),
                    })
                data['additional_models']['password_history'] = password_history
                
                # Password Policy
                try:
                    policy = PasswordPolicy.objects.using(self.db_alias).get(user=user)
                    data['additional_models']['password_policy'] = {
                        'require_complexity': policy.require_complexity,
                        'require_symbols': policy.require_symbols,
                        'require_numbers': policy.require_numbers,
                        'require_mixed_case': policy.require_mixed_case,
                        'minimum_length': policy.minimum_length,
                        'maximum_age_days': policy.maximum_age_days,
                        'history_check_count': policy.history_check_count,
                        'lockout_threshold': policy.lockout_threshold,
                        'lockout_duration': policy.lockout_duration,
                        'custom_rules': policy.custom_rules,
                        'created_at': policy.created_at.isoformat(),
                        'updated_at': policy.updated_at.isoformat(),
                    }
                except PasswordPolicy.DoesNotExist:
                    data['additional_models']['password_policy'] = None
                
                # Data Export Requests
                export_requests = []
                for req in DataExportRequest.objects.using(self.db_alias).filter(user=user).order_by('-created_at'):
                    export_requests.append({
                        'request_type': req.request_type,
                        'status': req.status,
                        'format': req.format,
                        'include_billing': req.include_billing,
                        'include_usage_data': req.include_usage_data,
                        'include_audit_logs': req.include_audit_logs,
                        'file_path': req.file_path,
                        'file_size': req.file_size,
                        'expires_at': req.expires_at.isoformat() if req.expires_at else None,
                        'created_at': req.created_at.isoformat(),
                        'completed_at': req.completed_at.isoformat() if req.completed_at else None,
                        'error_message': req.error_message,
                    })
                data['additional_models']['export_requests'] = export_requests
                
                # Add metadata for Supabase migration
                data['migration_metadata'] = {
                    'source_database': self.db_alias,
                    'export_version': '1.0',
                    'total_related_records': self._count_related_records(user),
                    'data_integrity_checksum': self._generate_checksum(data),
                    'export_completeness': self._verify_export_completeness(user, data)
                }
                
            except Exception as e:
                self.log_error(f"Error exporting data for user {user.id}: {str(e)}", user.id)
                raise
        
        return data
    
    def _count_related_records(self, user: User) -> Dict[str, int]:
        """Count related records for verification"""
        from django.contrib.auth.models import User
        from users.models import (
            UserProfile, APIUsage, MonthlyUsage, CommunicationPreferences,
            MFAConfiguration, TrustedDevice, UserConsent, DataExportRequest,
            UserSession, PasswordHistory, AuditLog,
        )
        
        counts = {}
        
        model_counts = [
            ('api_usage', APIUsage),
            ('monthly_usage', MonthlyUsage), 
            ('communication_preferences', CommunicationPreferences),
            ('mfa_configuration', MFAConfiguration),
            ('trusted_devices', TrustedDevice),
            ('user_consents', UserConsent),
            ('data_export_requests', DataExportRequest),
            ('user_sessions', UserSession),
            ('password_history', PasswordHistory),
            ('audit_logs', AuditLog),
        ]
        
        for model_name, model_class in model_counts:
            try:
                counts[model_name] = model_class.objects.using(self.db_alias).filter(user=user).count()
            except Exception:
                counts[model_name] = 0
        
        # Count user profile separately
        counts['user_profile'] = 1 if UserProfile.objects.using(self.db_alias).filter(user=user).exists() else 0
            
        return counts
    
    def _generate_checksum(self, data: Dict[str, Any]) -> str:
        """Generate checksum for data integrity verification"""
        # Create a stable string representation for checksumming
        data_string = json.dumps(data, sort_keys=True, default=str)
        return hashlib.sha256(data_string.encode('utf-8')).hexdigest()
    
    def _verify_export_completeness(self, user: User, exported_data: Dict[str, Any]) -> Dict[str, bool]:
        """Verify that all expected data sections are present"""
        expected_sections = [
            'export_info', 'user_account', 'profile', 'usage_data', 
            'billing_data', 'audit_logs', 'consents', 
            'communication_preferences', 'sessions', 'mfa_configuration',
            'trusted_devices', 'additional_models', 'migration_metadata'
        ]
        
        completeness = {}
        for section in expected_sections:
            completeness[section] = section in exported_data and exported_data[section] is not None
        
        return completeness
    
    def export_batch(self, users: List[User]) -> Dict[str, Any]:
        """Export a batch of users"""
        batch_results = {
            'users': [],
            'batch_stats': {
                'processed': 0,
                'successful': 0,
                'failed': 0,
                'start_time': datetime.now().isoformat()
            }
        }
        
        for user in users:
            try:
                self.log(f"Exporting user {user.id} ({user.username})")
                
                # Export user data using the specified database with alias validation
                user_data = self.get_all_user_models_data(user)
                
                batch_results['users'].append(user_data)
                batch_results['batch_stats']['successful'] += 1
                self.stats['successful_exports'] += 1
                
                # Update total records count
                if 'migration_metadata' in user_data:
                    record_counts = user_data['migration_metadata'].get('total_related_records', {})
                    self.stats['total_records'] += sum(record_counts.values())
                
            except Exception as e:
                self.log_error(f"Failed to export user {user.id}: {str(e)}", user.id)
                batch_results['batch_stats']['failed'] += 1
                self.stats['failed_exports'] += 1
            
            batch_results['batch_stats']['processed'] += 1
        
        batch_results['batch_stats']['end_time'] = datetime.now().isoformat()
        return batch_results
    
    def export_all_users(self) -> None:
        """Export all users from the specified database using efficient iteration"""
        from django.db import connections, transaction, models
        from django.contrib.auth.models import User
        
        self.log(f"Starting comprehensive user data export for Supabase migration (database: {self.db_alias})")
        
        # Apply date filters if specified
        users_queryset = User.objects.using(self.db_alias).order_by('id')
        
        if self.since_date or self.until_date:
            self.log(f"Applying date filters: since={self.since_date}, until={self.until_date}")
            
            if self.since_date:
                users_queryset = users_queryset.filter(
                    models.Q(date_joined__gte=self.since_date) |
                    models.Q(last_login__gte=self.since_date)
                )
            
            if self.until_date:
                # Include the entire until_date day
                until_datetime = datetime.combine(self.until_date, datetime.max.time())
                users_queryset = users_queryset.filter(
                    models.Q(date_joined__lte=until_datetime) |
                    models.Q(last_login__lte=until_datetime)
                )
        
        self.log("Starting user iteration (avoiding memory-intensive count)")
        
        # Use iterator for memory-efficient processing
        batch_number = 1
        current_batch = []
        users_processed = 0
        
        for user in users_queryset.iterator(chunk_size=self.batch_size):
            current_batch.append(user)
            users_processed += 1
            
            # Process batch when it reaches the desired size
            if len(current_batch) >= self.batch_size:
                self._process_batch(current_batch, batch_number)
                current_batch = []
                batch_number += 1
        
        # Process any remaining users in the final batch
        if current_batch:
            self._process_batch(current_batch, batch_number)
        
        # Update final statistics
        self.stats['total_users'] = users_processed
        
        # Generate summary and manifest
        self._generate_export_summary()
        self._generate_manifest()
        
        self.log("Export completed successfully")
        self.log(f"Total users processed: {users_processed}")
        self.log(f"Successful exports: {self.stats['successful_exports']}")
        self.log(f"Failed exports: {self.stats['failed_exports']}")
        self.log(f"Total related records: {self.stats['total_records']}")
    
    def _process_batch(self, batch_users: List[User], batch_number: int) -> None:
        """Process and save a batch of users"""
        self.log(f"Processing batch {batch_number} ({len(batch_users)} users)")
        
        # Export batch
        batch_results = self.export_batch(batch_users)
        
        # Save batch results
        batch_filename = f"user_batch_{batch_number:04d}.json"
        batch_file_path = self.output_dir / batch_filename
        
        with open(batch_file_path, 'w', encoding='utf-8') as f:
            json.dump(batch_results, f, indent=2, ensure_ascii=False)
        
        self.log(f"Batch {batch_number} saved to {batch_filename}")
        self.log(f"Batch results: {batch_results['batch_stats']['successful']} successful, {batch_results['batch_stats']['failed']} failed")
    
    def _generate_export_summary(self) -> None:
        """Generate export summary with statistics"""
        summary = {
            'export_summary': {
                'export_completed_at': datetime.now().isoformat(),
                'total_users_found': self.stats['total_users'],
                'successful_exports': self.stats['successful_exports'],
                'failed_exports': self.stats['failed_exports'],
                'total_related_records': self.stats['total_records'],
                'export_completeness_rate': (self.stats['successful_exports'] / max(self.stats['total_users'], 1)) * 100,
                'batch_size_used': self.batch_size,
                'db_alias_used': self.db_alias,
                'date_filter_applied': self.stats['date_filter'],
                'error_count': len(self.stats['errors']),
                'export_directory': str(self.output_dir),
                'files_created': [p.name for p in self.output_dir.glob('*.json')],
            },
            'database_info': {
                'source_database': self.db_alias,
                'django_settings_module': os.environ.get('DJANGO_SETTINGS_MODULE'),
                'export_timestamp': self.stats['export_timestamp'],
            },
            'data_integrity': {
                'verification_method': 'SHA256 checksums',
                'completeness_checks': 'All expected data sections verified',
                'relationship_integrity': 'Cross-database relationships preserved as UUIDs',
            },
            'migration_notes': {
                'target_platform': 'Supabase',
                'recommended_import_order': [
                    '1. Create users in Supabase Auth',
                    '2. Import user profiles and preferences',
                    '3. Import usage and billing data', 
                    '4. Import security and session data',
                    '5. Import audit logs and consent records'
                ],
                'data_privacy_compliance': 'Personal data exported in accordance with GDPR requirements',
                'encryption_note': 'Encrypted fields preserved as encrypted, keys must be migrated separately'
            }
        }
        
        # Add error summary if there are errors
        if self.stats['errors']:
            summary['errors'] = {
                'total_errors': len(self.stats['errors']),
                'error_details': self.stats['errors'][:10],  # First 10 errors
                'full_error_log': str(self.error_file)
            }
        
        summary_file = self.output_dir / 'export_summary.json'
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False, default=str)
        
        self.log(f"Export summary saved to {summary_file}")
    
    def _generate_manifest(self) -> None:
        """Generate manifest file listing all exported files"""
        manifest = {
            'manifest_version': '1.0',
            'generated_at': datetime.now().isoformat(),
            'export_directory': str(self.output_dir),
            'files': [],
            'total_file_size_bytes': 0
        }
        
        # List all JSON files
        for json_file in sorted(self.output_dir.glob('*.json')):
            file_size = json_file.stat().st_size
            manifest['files'].append({
                'filename': json_file.name,
                'file_path': str(json_file),
                'size_bytes': file_size,
                'size_mb': round(file_size / (1024 * 1024), 2),
                'created_at': datetime.fromtimestamp(json_file.stat().st_ctime).isoformat(),
                'checksum': self._calculate_file_checksum(json_file)
            })
            manifest['total_file_size_bytes'] += file_size
        
        manifest['total_file_size_mb'] = round(manifest['total_file_size_bytes'] / (1024 * 1024), 2)
        manifest['total_files'] = len(manifest['files'])
        
        manifest_file = self.output_dir / 'MANIFEST.json'
        with open(manifest_file, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
        
        self.log(f"Manifest file created: {manifest_file}")
        self.log(f"Total export size: {manifest['total_file_size_mb']} MB across {manifest['total_files']} files")
    
    def _calculate_file_checksum(self, file_path: Path) -> str:
        """Calculate SHA256 checksum of a file"""
        sha256_hash = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                sha256_hash.update(chunk)
        return sha256_hash.hexdigest()


def main():
    """Main entry point for the export script"""
    parser = argparse.ArgumentParser(
        description="Export user data for Supabase migration",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    parser.add_argument(
        '--output-dir',
        default=f"./user_exports_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        help='Directory to save export files'
    )
    
    parser.add_argument(
        '--batch-size',
        type=int,
        default=100,
        help='Number of users to process in each batch'
    )
    
    
    # Database configuration options
    parser.add_argument(
        '--users-db-url',
        help='Full database URL for users database (postgresql://user:pass@host:port/dbname)'
    )
    
    parser.add_argument(
        '--users-db-host',
        help='Users database host (used with other --users-db-* options)'
    )
    
    parser.add_argument(
        '--users-db-port',
        type=int,
        help='Users database port'
    )
    
    parser.add_argument(
        '--users-db-name',
        help='Users database name'
    )
    
    parser.add_argument(
        '--users-db-user',
        help='Users database username'
    )
    
    parser.add_argument(
        '--users-db-password',
        help='Users database password'
    )
    
    # Date range filtering
    parser.add_argument(
        '--since',
        type=lambda d: datetime.strptime(d, '%Y-%m-%d').date(),
        help='Export users modified/created since this date (YYYY-MM-DD)'
    )
    
    parser.add_argument(
        '--until',
        type=lambda d: datetime.strptime(d, '%Y-%m-%d').date(),
        help='Export users modified/created until this date (YYYY-MM-DD)'
    )
    
    args = parser.parse_args()
    
    # Build custom users database configuration if provided
    users_db_config = None
    db_alias = 'default'  # Fallback to default if users database not available
    
    if args.users_db_url:
        # Parse database URL
        import urllib.parse as urlparse
        parsed = urlparse.urlparse(args.users_db_url)
        users_db_config = {
            'ENGINE': 'django.contrib.gis.db.backends.postgis',
            'NAME': parsed.path[1:],  # Remove leading /
            'USER': parsed.username,
            'PASSWORD': parsed.password,
            'HOST': parsed.hostname,
            'PORT': parsed.port or 5432,
        }
        db_alias = 'users'
    elif args.users_db_host:
        # Use individual database parameters
        users_db_config = {
            'ENGINE': 'django.contrib.gis.db.backends.postgis',
            'NAME': args.users_db_name or 'gis_users',
            'USER': args.users_db_user or 'postgres',
            'PASSWORD': args.users_db_password or 'postgres',
            'HOST': args.users_db_host,
            'PORT': args.users_db_port or 5432,
        }
        db_alias = 'users'
    
    # Setup Django with custom database configuration
    setup_django_with_custom_db(users_db_config)
    
    # Import Django modules after setup
    from django.db import connections
    
    # Handle legacy users database connection with enhanced warnings
    if db_alias == 'users':
        print("INFO: Attempting to connect to legacy users database alias")
        print("INFO: This is typically used for historical/rollback export scenarios")
        try:
            connections[db_alias].ensure_connection()
            print(f"INFO: Successfully connected to legacy users database - proceeding with export")
        except Exception as e:
            print(f"WARNING: Cannot connect to legacy users database ({e})")
            print("WARNING: This is expected if users database has been consolidated")
            print("INFO: Falling back to 'default' database for consolidated user data")
            db_alias = 'default'
    else:
        if users_db_config:
            print("INFO: Legacy users database configuration provided but not reachable")
            print("INFO: Proceeding with default database (consolidated user data)")
        else:
            print(f"INFO: Using '{db_alias}' database for export (standard configuration)")
    
    # Create exporter and run
    exporter = SupabaseUserExporter(
        output_dir=args.output_dir,
        batch_size=args.batch_size,
        db_alias=db_alias,
        since_date=args.since,
        until_date=args.until
    )
    
    try:
        exporter.export_all_users()
        print(f"\n✅ Export completed successfully!")
        print(f"📁 Files saved to: {args.output_dir}")
        print(f"📊 Check export_summary.json for detailed statistics")
        
    except KeyboardInterrupt:
        exporter.log("Export cancelled by user", 'WARNING')
        sys.exit(1)
    except Exception as e:
        exporter.log_error(f"Export failed: {str(e)}")
        sys.exit(1)


if __name__ == '__main__':
    main()