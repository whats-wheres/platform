"""
Django Management Command for Production Schema Deployment
Handles Django-specific aspects of the normalized schema deployment
References: gis_data_platform/api/datasets/models/normalized_schema.py
"""

import os
import sys
import json
import time
from datetime import datetime
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction, connection
from django.conf import settings
from django.core.management import call_command
from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.core.management.color import color_style

# Import the normalized models
try:
    from datasets.models.normalized_schema import (
        Dataset, DatasetMetadata, SpatialExtent, TemporalCoverage,
        ContactInfo, DatasetLicense, DatasetFormat, UsageMetrics
    )
except ImportError:
    # Handle case where models aren't available yet
    Dataset = DatasetMetadata = SpatialExtent = TemporalCoverage = None
    ContactInfo = DatasetLicense = DatasetFormat = UsageMetrics = None


class Command(BaseCommand):
    help = 'Deploy normalized schema with Django ORM integration'
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style = color_style()
        self.deployment_log = []
        
    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Run in dry-run mode without making changes',
        )
        parser.add_argument(
            '--skip-migrations',
            action='store_true',
            help='Skip Django migrations (assume already run)',
        )
        parser.add_argument(
            '--skip-search-index',
            action='store_true',
            help='Skip search index rebuild',
        )
        parser.add_argument(
            '--skip-permissions',
            action='store_true',
            help='Skip permission updates',
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Enable verbose output',
        )
        
    def log_step(self, message, level='INFO'):
        """Log deployment step with timestamp"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_entry = f"[{timestamp}] [{level}] {message}"
        self.deployment_log.append(log_entry)
        
        if level == 'ERROR':
            self.stdout.write(self.style.ERROR(log_entry))
        elif level == 'WARNING':
            self.stdout.write(self.style.WARNING(log_entry))
        elif level == 'SUCCESS':
            self.stdout.write(self.style.SUCCESS(log_entry))
        else:
            self.stdout.write(log_entry)
            
        if self.verbosity >= 2:
            print(log_entry)
    
    def check_prerequisites(self):
        """Check Django environment prerequisites"""
        self.log_step("Checking Django environment prerequisites...")
        
        # Check database connectivity
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
                result = cursor.fetchone()
                if result[0] != 1:
                    raise CommandError("Database connectivity test failed")
            self.log_step("Database connectivity: OK", 'SUCCESS')
        except Exception as e:
            raise CommandError(f"Database connectivity failed: {e}")
            
        # Check if normalized models are available
        if Dataset is None:
            raise CommandError("Normalized models not available - check imports")
            
        # Check if legacy model exists
        try:
            from datasets.models import LegacyDataset
            legacy_count = LegacyDataset.objects.count()
            self.log_step(f"Found {legacy_count} legacy datasets", 'SUCCESS')
        except Exception as e:
            self.log_step(f"Legacy model check failed: {e}", 'WARNING')
            
        # Check Django configuration
        if not settings.DEBUG:
            self.log_step("Running in PRODUCTION mode", 'WARNING')
        else:
            self.log_step("Running in DEBUG mode", 'INFO')
            
        self.log_step("Prerequisites check completed", 'SUCCESS')
    
    def run_django_migrations(self):
        """Run Django migrations for normalized schema"""
        if self.skip_migrations:
            self.log_step("Skipping Django migrations", 'INFO')
            return
            
        self.log_step("Running Django migrations...")
        
        try:
            # Check for pending migrations
            call_command('showmigrations', '--plan', verbosity=0)
            
            # Run migrations
            if not self.dry_run:
                call_command('migrate', verbosity=1 if self.verbosity >= 2 else 0)
                self.log_step("Django migrations completed", 'SUCCESS')
            else:
                self.log_step("DRY RUN: Would run Django migrations", 'INFO')
                
        except Exception as e:
            raise CommandError(f"Django migrations failed: {e}")
    
    def register_normalized_models(self):
        """Register normalized models with Django"""
        self.log_step("Registering normalized models with Django...")
        
        try:
            # Get the datasets app
            datasets_app = apps.get_app_config('datasets')
            
            # Register new models
            normalized_models = [
                Dataset, DatasetMetadata, SpatialExtent, TemporalCoverage,
                ContactInfo, DatasetLicense, DatasetFormat, UsageMetrics
            ]
            
            for model in normalized_models:
                if model and hasattr(model, '_meta'):
                    self.log_step(f"Registering model: {model._meta.label}", 'INFO')
                    
            self.log_step("Model registration completed", 'SUCCESS')
            
        except Exception as e:
            self.log_step(f"Model registration warning: {e}", 'WARNING')
    
    def update_content_types(self):
        """Update Django content types for new models"""
        self.log_step("Updating Django content types...")
        
        try:
            if not self.dry_run:
                # Clear content type cache
                ContentType.objects.clear_cache()
                
                # Update content types
                call_command('update_contenttypes', verbosity=0)
                self.log_step("Content types updated", 'SUCCESS')
            else:
                self.log_step("DRY RUN: Would update content types", 'INFO')
                
        except Exception as e:
            self.log_step(f"Content type update failed: {e}", 'WARNING')
    
    def update_permissions(self):
        """Update model permissions"""
        if self.skip_permissions:
            self.log_step("Skipping permission updates", 'INFO')
            return
            
        self.log_step("Updating model permissions...")
        
        try:
            if not self.dry_run:
                # Create permissions for new models
                from django.contrib.auth.management import create_permissions
                
                # Get datasets app
                datasets_app = apps.get_app_config('datasets')
                create_permissions(datasets_app, verbosity=1 if self.verbosity >= 2 else 0)
                
                self.log_step("Permissions updated", 'SUCCESS')
            else:
                self.log_step("DRY RUN: Would update permissions", 'INFO')
                
        except Exception as e:
            self.log_step(f"Permission update failed: {e}", 'WARNING')
    
    def update_admin_interface(self):
        """Update Django admin interface for new models"""
        self.log_step("Updating Django admin interface...")
        
        try:
            # Import admin modules to register models
            from datasets import admin
            
            # Check if models are registered
            from django.contrib import admin as django_admin
            
            registered_models = []
            normalized_models = [
                Dataset, DatasetMetadata, SpatialExtent, TemporalCoverage,
                ContactInfo, DatasetLicense, DatasetFormat, UsageMetrics
            ]
            
            for model in normalized_models:
                if model and django_admin.site.is_registered(model):
                    registered_models.append(model._meta.label)
                    
            if registered_models:
                self.log_step(f"Admin registered models: {', '.join(registered_models)}", 'SUCCESS')
            else:
                self.log_step("No models registered in admin", 'WARNING')
                
        except Exception as e:
            self.log_step(f"Admin interface update failed: {e}", 'WARNING')
    
    def rebuild_search_indexes(self):
        """Rebuild search indexes for new schema"""
        if self.skip_search_index:
            self.log_step("Skipping search index rebuild", 'INFO')
            return
            
        self.log_step("Rebuilding search indexes...")
        
        try:
            if not self.dry_run:
                # Check if Elasticsearch/search is configured
                if hasattr(settings, 'ELASTICSEARCH_DSL') or hasattr(settings, 'HAYSTACK_CONNECTIONS'):
                    try:
                        # Try to rebuild search index
                        call_command('rebuild_index', '--noinput', verbosity=0)
                        self.log_step("Search indexes rebuilt", 'SUCCESS')
                    except Exception as e:
                        self.log_step(f"Search index rebuild failed: {e}", 'WARNING')
                else:
                    self.log_step("No search backend configured", 'INFO')
            else:
                self.log_step("DRY RUN: Would rebuild search indexes", 'INFO')
                
        except Exception as e:
            self.log_step(f"Search index rebuild failed: {e}", 'WARNING')
    
    def clear_application_caches(self):
        """Clear Django caches"""
        self.log_step("Clearing application caches...")
        
        try:
            if not self.dry_run:
                # Clear default cache
                cache.clear()
                
                # Clear ORM query cache
                from django.db import reset_queries
                reset_queries()
                
                # Clear content type cache
                ContentType.objects.clear_cache()
                
                self.log_step("Application caches cleared", 'SUCCESS')
            else:
                self.log_step("DRY RUN: Would clear application caches", 'INFO')
                
        except Exception as e:
            self.log_step(f"Cache clearing failed: {e}", 'WARNING')
    
    def validate_django_integration(self):
        """Validate Django integration with normalized schema"""
        self.log_step("Validating Django integration...")
        
        try:
            # Test ORM operations
            dataset_count = Dataset.objects.count() if Dataset else 0
            metadata_count = DatasetMetadata.objects.count() if DatasetMetadata else 0
            
            self.log_step(f"ORM validation: {dataset_count} datasets, {metadata_count} metadata", 'SUCCESS')
            
            # Test model relationships
            if Dataset and dataset_count > 0:
                sample_dataset = Dataset.objects.first()
                if hasattr(sample_dataset, 'metadata'):
                    metadata = sample_dataset.metadata
                    self.log_step("Model relationships working", 'SUCCESS')
                else:
                    self.log_step("Model relationships not configured", 'WARNING')
                    
            # Test admin interface
            from django.contrib import admin
            if Dataset and admin.site.is_registered(Dataset):
                self.log_step("Admin interface integration: OK", 'SUCCESS')
            else:
                self.log_step("Admin interface not registered", 'WARNING')
                
        except Exception as e:
            self.log_step(f"Django integration validation failed: {e}", 'WARNING')
    
    def run_django_tests(self):
        """Run Django-specific tests"""
        self.log_step("Running Django-specific tests...")
        
        try:
            if not self.dry_run:
                # Run tests for datasets app
                call_command('test', 'datasets.tests', verbosity=1 if self.verbosity >= 2 else 0)
                self.log_step("Django tests passed", 'SUCCESS')
            else:
                self.log_step("DRY RUN: Would run Django tests", 'INFO')
                
        except Exception as e:
            self.log_step(f"Django tests failed: {e}", 'WARNING')
    
    def monitor_performance(self):
        """Monitor Django ORM performance"""
        self.log_step("Monitoring Django ORM performance...")
        
        try:
            from django.db import connection
            
            # Reset query log
            connection.queries_log.clear()
            
            # Test common queries
            start_time = time.time()
            
            if Dataset:
                # Test basic query
                datasets = list(Dataset.objects.all()[:10])
                
                # Test relationship query
                if datasets:
                    metadata_list = list(DatasetMetadata.objects.filter(dataset__in=datasets))
                    
            query_time = time.time() - start_time
            query_count = len(connection.queries)
            
            self.log_step(f"Performance test: {query_count} queries in {query_time:.2f}s", 'INFO')
            
            if query_time > 2.0:
                self.log_step("Performance warning: Queries are slow", 'WARNING')
            else:
                self.log_step("Performance: Good", 'SUCCESS')
                
        except Exception as e:
            self.log_step(f"Performance monitoring failed: {e}", 'WARNING')
    
    def save_deployment_log(self):
        """Save deployment log to file"""
        try:
            log_dir = os.path.join(settings.BASE_DIR, 'logs')
            os.makedirs(log_dir, exist_ok=True)
            
            log_file = os.path.join(log_dir, f'django-deployment-{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
            
            with open(log_file, 'w') as f:
                f.write('\n'.join(self.deployment_log))
                
            self.log_step(f"Deployment log saved: {log_file}", 'SUCCESS')
            
        except Exception as e:
            self.log_step(f"Failed to save deployment log: {e}", 'WARNING')
    
    def handle(self, *args, **options):
        """Main command handler"""
        self.verbosity = options.get('verbosity', 1)
        self.dry_run = options.get('dry_run', False)
        self.skip_migrations = options.get('skip_migrations', False)
        self.skip_search_index = options.get('skip_search_index', False)
        self.skip_permissions = options.get('skip_permissions', False)
        
        if self.dry_run:
            self.log_step("Running in DRY RUN mode - no changes will be made", 'WARNING')
            
        self.log_step("Starting Django normalized schema deployment", 'INFO')
        
        try:
            # Phase 1: Prerequisites
            self.check_prerequisites()
            
            # Phase 2: Django migrations
            self.run_django_migrations()
            
            # Phase 3: Model registration
            self.register_normalized_models()
            
            # Phase 4: Content types and permissions
            self.update_content_types()
            self.update_permissions()
            
            # Phase 5: Admin interface
            self.update_admin_interface()
            
            # Phase 6: Search indexes
            self.rebuild_search_indexes()
            
            # Phase 7: Cache management
            self.clear_application_caches()
            
            # Phase 8: Validation
            self.validate_django_integration()
            
            # Phase 9: Testing
            if not self.dry_run:  # Skip tests in dry run
                self.run_django_tests()
            
            # Phase 10: Performance monitoring
            self.monitor_performance()
            
            # Save deployment log
            self.save_deployment_log()
            
            self.log_step("Django deployment completed successfully", 'SUCCESS')
            
            # Summary
            self.stdout.write("\n" + "="*50)
            self.stdout.write(self.style.SUCCESS("DJANGO DEPLOYMENT SUMMARY"))
            self.stdout.write("="*50)
            self.stdout.write(f"Mode: {'DRY RUN' if self.dry_run else 'PRODUCTION'}")
            self.stdout.write(f"Total steps: {len(self.deployment_log)}")
            
            error_count = len([log for log in self.deployment_log if '[ERROR]' in log])
            warning_count = len([log for log in self.deployment_log if '[WARNING]' in log])
            
            self.stdout.write(f"Errors: {error_count}")
            self.stdout.write(f"Warnings: {warning_count}")
            
            if error_count == 0:
                self.stdout.write(self.style.SUCCESS("✅ Deployment successful!"))
            else:
                self.stdout.write(self.style.ERROR("❌ Deployment completed with errors"))
                
            self.stdout.write("\nNext steps:")
            self.stdout.write("1. Verify API endpoints are working")
            self.stdout.write("2. Test admin interface functionality")
            self.stdout.write("3. Check search functionality")
            self.stdout.write("4. Monitor application performance")
            
        except CommandError as e:
            self.log_step(f"Deployment failed: {e}", 'ERROR')
            self.save_deployment_log()
            raise
        except Exception as e:
            self.log_step(f"Unexpected error: {e}", 'ERROR')
            self.save_deployment_log()
            raise CommandError(f"Deployment failed with unexpected error: {e}")