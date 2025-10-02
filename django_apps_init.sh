#!/bin/bash

# Script to create Django app structure
# Run this from the api/ directory

echo "Creating Django app structure..."

# Create Django project if it doesn't exist
if [ ! -f "manage.py" ]; then
    django-admin startproject gis_project .
fi

# Create Django apps
python manage.py startapp core
python manage.py startapp datasets
python manage.py startapp search

# Create __init__.py files for app modules
touch core/__init__.py
touch datasets/__init__.py
touch search/__init__.py

# Create admin.py files
cat > core/admin.py << 'EOF'
from django.contrib import admin
from .models import DataSource, HarvestJob

@admin.register(DataSource)
class DataSourceAdmin(admin.ModelAdmin):
    list_display = ['name', 'source_type', 'is_active', 'last_harvested']
    list_filter = ['source_type', 'is_active']
    search_fields = ['name', 'description']

@admin.register(HarvestJob)
class HarvestJobAdmin(admin.ModelAdmin):
    list_display = ['data_source', 'status', 'started_at', 'completed_at', 'records_processed']
    list_filter = ['status', 'data_source']
    readonly_fields = ['id', 'created_at', 'updated_at']
EOF

cat > datasets/admin.py << 'EOF'
from django.contrib import admin
from django.contrib.gis.admin import OSMGeoAdmin
from .models import Dataset, DatasetAsset, DatasetCollection

@admin.register(Dataset)
class DatasetAdmin(OSMGeoAdmin):
    list_display = ['title', 'data_source', 'format', 'is_public', 'created_at']
    list_filter = ['data_source', 'format', 'is_public', 'is_available']
    search_fields = ['title', 'description', 'keywords']
    readonly_fields = ['id', 'created_at', 'updated_at']
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'description', 'keywords', 'data_source', 'external_id')
        }),
        ('Temporal Information', {
            'fields': ('temporal_start', 'temporal_end')
        }),
        ('Spatial Information', {
            'fields': ('bbox_north', 'bbox_south', 'bbox_east', 'bbox_west', 'geometry')
        }),
        ('Data Characteristics', {
            'fields': ('format', 'file_size', 'resolution')
        }),
        ('Status', {
            'fields': ('is_public', 'is_available')
        }),
        ('Metadata', {
            'fields': ('metadata',),
            'classes': ('collapse',)
        })
    )

@admin.register(DatasetAsset)
class DatasetAssetAdmin(admin.ModelAdmin):
    list_display = ['dataset', 'key', 'title', 'media_type', 'file_size']
    list_filter = ['media_type']
    search_fields = ['dataset__title', 'key', 'title']

@admin.register(DatasetCollection)
class DatasetCollectionAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_at']
    search_fields = ['name', 'description']
    filter_horizontal = ['datasets']
EOF

cat > search/admin.py << 'EOF'
from django.contrib import admin

# Register your models here.
EOF

# Create apps.py files
cat > core/apps.py << 'EOF'
from django.apps import AppConfig

class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
EOF

cat > datasets/apps.py << 'EOF'
from django.apps import AppConfig

class DatasetsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'datasets'
EOF

cat > search/apps.py << 'EOF'
from django.apps import AppConfig

class SearchConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'search'
EOF

# Create empty __init__.py files for models and views that don't exist yet
touch search/models.py
echo "# Create your models here." > search/models.py

# Create management commands directories
mkdir -p core/management/commands
mkdir -p datasets/management/commands
touch core/management/__init__.py
touch core/management/commands/__init__.py
touch datasets/management/__init__.py
touch datasets/management/commands/__init__.py

# Create a sample management command for data harvesting
cat > datasets/management/commands/harvest_data.py << 'EOF'
from django.core.management.base import BaseCommand
from django.utils import timezone
from core.models import DataSource, HarvestJob
from datasets.models import Dataset
import requests
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Harvest data from configured sources'

    def add_arguments(self, parser):
        parser.add_argument('--source', type=str, help='Harvest from specific source')
        parser.add_argument('--dry-run', action='store_true', help='Run without making changes')

    def handle(self, *args, **options):
        sources = DataSource.objects.filter(is_active=True)
        
        if options['source']:
            sources = sources.filter(name__icontains=options['source'])

        self.stdout.write(f"Found {sources.count()} active data sources")

        for source in sources:
            self.stdout.write(f"Processing {source.name}...")
            
            if not options['dry_run']:
                job = HarvestJob.objects.create(
                    data_source=source,
                    status='RUNNING',
                    started_at=timezone.now()
                )
                
                try:
                    # This is a placeholder - implement actual harvesting logic
                    # based on source type (STAC, OGC, etc.)
                    self.harvest_source(source, job)
                    
                    job.status = 'COMPLETED'
                    job.completed_at = timezone.now()
                    job.save()
                    
                except Exception as e:
                    job.status = 'FAILED'
                    job.error_message = str(e)
                    job.completed_at = timezone.now()
                    job.save()
                    logger.error(f"Harvest failed for {source.name}: {e}")

    def harvest_source(self, source, job):
        """Implement source-specific harvesting logic"""
        # This is a placeholder for actual implementation
        self.stdout.write(f"Would harvest from {source.name} ({source.source_type})")
        pass
EOF

echo "Django app structure created successfully!"
echo ""
echo "Next steps:"
echo "1. Run: python manage.py makemigrations"
echo "2. Run: python manage.py migrate"
echo "3. Run: python manage.py createsuperuser"
echo "4. Run: python manage.py collectstatic"