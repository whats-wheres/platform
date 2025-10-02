<<<<<<< HEAD
﻿# Register your models here.
=======
"""
Django admin configuration for the normalized dataset models.

This module provides comprehensive admin interfaces for managing
datasets and their related normalized data structures.
"""

from django.contrib import admin
from django.contrib.gis.admin import OSMGeoAdmin
from django.db import models
from django.forms import TextInput
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.http import HttpResponseRedirect
from django.contrib.admin.helpers import ActionForm
from django.contrib import messages
from django import forms
from typing import Dict, List
import logging

from .models import (
    # Normalized schema models
    Dataset, Country, DatasetCoverage, DatasetEndpoint,
    DatasetCountry, Classification, DatasetClassification,
    DatasetUsage, DatasetMetadata, ProcessingLog,
    
    # Regional harvesting models
    HarvestRegion, RegionalHarvestLog,
    
    # Legacy and related models
    LegacyDataset, GlobalGazetteer, DatasetAsset, 
    DatasetCollection, DatasetViewHistory
)

# Import harvesting system components  
from .harvesters.registry import get_harvester_registry
from .tasks import start_harvest_task

logger = logging.getLogger(__name__)


# Custom Action Forms
class HierarchicalHarvesterSelectionForm(ActionForm):
    """Hierarchical harvester selection form with tree-like category structure and country selection."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Get registry and categorise harvesters
        registry = get_harvester_registry()
        harvesters_dict = registry.get_available_harvesters()
        harvesters = list(harvesters_dict.values())
        
        # Group harvesters by primary category
        categories = {}
        for harvester in harvesters:
            # Use first category as primary, or 'general' if none
            primary_category = harvester.data_categories[0] if harvester.data_categories else 'general'
            if primary_category not in categories:
                categories[primary_category] = []
            categories[primary_category].append(harvester)
        
        # Store for template access
        self.harvester_categories = categories
        self.all_harvesters = harvesters
        
        # TARGET TYPE SELECTION (NEW)
        self.fields['target_type'] = forms.ChoiceField(
            choices=[
                ('regions', 'Harvest Selected Regions'),
                ('countries', 'Harvest Selected Countries')
            ],
            initial='regions',
            widget=forms.RadioSelect,
            label='Harvest Target Type',
            help_text='Choose whether to harvest by regional groupings or individual countries'
        )
        
        # COUNTRY SELECTION (NEW) - Fixed import and added extensive debugging
        logger.info("=== COUNTRY SELECTION DEBUG START ===")

        try:
            logger.info("Attempting to import Country model from .models.normalized_schema")
            from .models.normalized_schema import Country
            logger.info("✓ Country model imported successfully")

            logger.info("Querying all countries from database...")
            countries = Country.objects.all().order_by('name')
            country_count = countries.count()
            logger.info(f"Database query returned {country_count} countries")

            if country_count == 0:
                logger.warning("⚠️ No countries found in database - using sample countries for development")
                logger.info("Possible causes: 1) Country data not imported yet 2) Need to run country import command")

                # Provide sample countries for development/testing
                sample_countries = [
                    ('Europe', [
                        ('GBR', 'United Kingdom (GBR)'),
                        ('FRA', 'France (FRA)'),
                        ('DEU', 'Germany (DEU)'),
                        ('ITA', 'Italy (ITA)'),
                        ('ESP', 'Spain (ESP)'),
                        ('NLD', 'Netherlands (NLD)'),
                        ('BEL', 'Belgium (BEL)'),
                        ('CHE', 'Switzerland (CHE)'),
                        ('AUT', 'Austria (AUT)'),
                        ('IRL', 'Ireland (IRL)'),
                    ]),
                    ('North America', [
                        ('USA', 'United States (USA)'),
                        ('CAN', 'Canada (CAN)'),
                        ('MEX', 'Mexico (MEX)'),
                    ]),
                    ('Asia', [
                        ('CHN', 'China (CHN)'),
                        ('IND', 'India (IND)'),
                        ('JPN', 'Japan (JPN)'),
                        ('KOR', 'South Korea (KOR)'),
                        ('AUS', 'Australia (AUS)'),
                    ]),
                ]

                self.country_groups = sample_countries
                country_choices = sample_countries
                logger.info(f"✓ Using {len(sample_countries)} sample continent groups for development")
            else:
                # Debug first few countries
                first_3_countries = list(countries[:3])
                logger.info(f"First 3 countries: {[(c.name, c.alpha_3) for c in first_3_countries]}")

                # Group countries by continent for better organisation
                logger.info("Grouping countries by continent...")
                continent_groups = self._group_countries_by_continent(countries)
                logger.info(f"Created {len(continent_groups)} continent groups: {list(continent_groups.keys())}")

                country_choices = []
                for continent, country_list in continent_groups.items():
                    continent_countries = [
                        (country.alpha_3, f"{country.name} ({country.alpha_3})")
                        for country in country_list
                    ]
                    country_choices.append((continent, continent_countries))
                    logger.info(f"Continent '{continent}': {len(country_list)} countries")

                # Store grouped countries for template
                self.country_groups = country_choices
                logger.info(f"✓ Successfully created country_groups with {len(self.country_groups)} continents")

        except ImportError as e:
            logger.error(f"❌ Failed to import Country model: {e}")
            logger.error("This likely means normalized schema migrations haven't been applied")
            country_choices = []
            self.country_groups = []
        except Exception as e:
            logger.error(f"❌ Error loading countries for harvest form: {e}")
            logger.error(f"Exception type: {type(e).__name__}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            country_choices = []
            self.country_groups = []

        logger.info(f"Final country_groups length: {len(getattr(self, 'country_groups', []))}")
        logger.info("=== COUNTRY SELECTION DEBUG END ===")

        # Alternative approach: try importing from .models directly as fallback
        if not hasattr(self, 'country_groups') or not self.country_groups:
            logger.info("=== TRYING FALLBACK IMPORT ===")
            try:
                from .models import Country as FallbackCountry
                logger.info("✓ Fallback Country import successful")
                fallback_countries = FallbackCountry.objects.all()[:5]  # Just test a few
                logger.info(f"Fallback query returned {fallback_countries.count()} countries")
                if fallback_countries.count() > 0:
                    logger.info("✓ Fallback approach found countries - will use this import path")
                    # Set a flag to know which import worked
                    self._country_import_method = 'fallback'
            except Exception as fallback_e:
                logger.error(f"❌ Fallback import also failed: {fallback_e}")
                self._country_import_method = 'failed'
        
        # FIXED: Use MultipleHiddenInput to prevent Django auto-rendering of countries field
        # Our custom hierarchical structure in the template will handle all visual rendering
        self.fields['countries'] = forms.MultipleChoiceField(
            choices=[choice for group in country_choices for choice in group[1]],
            required=False,
            widget=forms.MultipleHiddenInput,  # CHANGED: Prevents auto-rendering of checkboxes
            label='Select Countries',
            help_text='Choose specific countries to harvest (only active when "Harvest Selected Countries" is selected)'
        )
        
        # Quick select all option for harvesters
        self.fields['select_all_harvesters'] = forms.BooleanField(
            required=False,
            initial=True,
            label=f'Select All Available Harvesters ({len(harvesters)} total)',
            help_text='Select all harvesters for comprehensive data coverage'
        )
        
        # Individual harvester checkboxes only - template handles hierarchy
        for harvester in sorted(harvesters, key=lambda h: h.name):
            field_name = f'harvester_{harvester.code}'
            
            # Compact but informative labels
            regions = ', '.join(harvester.supported_regions[:2])
            if len(harvester.supported_regions) > 2:
                regions += f' (+{len(harvester.supported_regions) - 2} more)'
            
            auth_status = 'Auth required' if harvester.requires_auth else 'No auth'
            
            self.fields[field_name] = forms.BooleanField(
                required=False,
                initial=True,
                label=harvester.name,
                help_text=f'{regions} • {auth_status}'
            )
        
        # Operation configuration
        self.fields['operation_type'] = forms.ChoiceField(
            choices=[
                ('full_harvest', 'Full Harvest'),
                ('incremental_harvest', 'Incremental Harvest'), 
                ('metadata_refresh', 'Metadata Refresh'),
            ],
            initial='full_harvest',
            help_text='Complete discovery, updates only, or metadata refresh'
        )
        
        self.fields['max_results'] = forms.IntegerField(
            initial=1000,
            min_value=1,
            max_value=10000,
            help_text='Maximum datasets per harvester (1-10000)'
        )
    
    def _group_countries_by_continent(self, countries):
        """Group countries by continent for better organisation."""
        # Simplified continent mapping - in a real implementation, this would use a proper mapping
        continent_mapping = {
            # Europe
            'GBR': 'Europe', 'FRA': 'Europe', 'DEU': 'Europe', 'ITA': 'Europe', 'ESP': 'Europe',
            'NLD': 'Europe', 'BEL': 'Europe', 'CHE': 'Europe', 'AUT': 'Europe', 'IRL': 'Europe',
            'PRT': 'Europe', 'POL': 'Europe', 'CZE': 'Europe', 'HUN': 'Europe', 'SVK': 'Europe',
            'SVN': 'Europe', 'HRV': 'Europe', 'SRB': 'Europe', 'BGR': 'Europe', 'ROU': 'Europe',
            'GRC': 'Europe', 'CYP': 'Europe', 'MLT': 'Europe', 'LUX': 'Europe', 'DNK': 'Europe',
            'SWE': 'Europe', 'NOR': 'Europe', 'FIN': 'Europe', 'EST': 'Europe', 'LVA': 'Europe',
            'LTU': 'Europe', 'ISL': 'Europe',
            
            # North America
            'USA': 'North America', 'CAN': 'North America', 'MEX': 'North America',
            
            # Asia
            'CHN': 'Asia', 'IND': 'Asia', 'JPN': 'Asia', 'KOR': 'Asia', 'THA': 'Asia',
            'VNM': 'Asia', 'MYS': 'Asia', 'SGP': 'Asia', 'IDN': 'Asia', 'PHL': 'Asia',
            
            # Others will be grouped as 'Other'
        }
        
        continent_groups = {
            'Europe': [],
            'North America': [],
            'Asia': [],
            'Africa': [],
            'South America': [],
            'Oceania': [],
            'Other': []
        }
        
        for country in countries:
            continent = continent_mapping.get(country.alpha_3, 'Other')
            if continent not in continent_groups:
                continent_groups[continent] = []
            continent_groups[continent].append(country)
        
        # Remove empty groups and return in a logical order
        ordered_continents = ['Europe', 'North America', 'Asia', 'Africa', 'South America', 'Oceania', 'Other']
        return {continent: continent_groups[continent] 
                for continent in ordered_continents 
                if continent_groups[continent]}
    
    def get_categories_with_harvesters(self):
        """Get categories with their harvesters for template rendering."""
        result = []
        for category, harvesters in sorted(self.harvester_categories.items()):
            category_info = {
                'name': category,
                'display_name': category.replace('_', ' ').title(),
                'harvesters': sorted(harvesters, key=lambda h: h.name),
                'count': len(harvesters)
            }
            result.append(category_info)
        return result
    
    def get_country_groups(self):
        """Get grouped countries for template rendering."""
        logger.info("🔍 get_country_groups() called from template")
        country_groups = getattr(self, 'country_groups', [])
        logger.info(f"🔍 Returning {len(country_groups)} country groups to template")
        if country_groups:
            for continent, countries in country_groups:
                logger.info(f"🔍 Continent '{continent}' has {len(countries)} countries")
        else:
            logger.warning("🔍 No country groups available - returning empty list")
        return country_groups


# Dynamic Admin Actions Generator
class HarvestActionMixin:
    """Mixin to add dynamic harvest actions to admin classes."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Set custom action form
        self.action_form = HierarchicalHarvesterSelectionForm
        
        # Add dynamic actions
        self._add_dynamic_actions()
    
    def _add_dynamic_actions(self):
        """Dynamically add harvest actions based on available harvesters."""
        registry = get_harvester_registry()
        harvesters_dict = registry.get_available_harvesters()
        harvesters = list(harvesters_dict.values())
        
        # Group by categories for category-based actions
        categories = {}
        for harvester in harvesters:
            for category in harvester.data_categories:
                if category not in categories:
                    categories[category] = []
                categories[category].append(harvester.code)
        
        # Add quick harvest all action
        def harvest_all_sources(modeladmin, request, queryset):
            """Quick harvest using all available data sources."""
            return self._execute_harvest_action(
                modeladmin, request, queryset,
                harvester_codes=None,  # None means all harvesters
                operation_name="All Sources"
            )
        
        harvest_all_sources.short_description = "🚀 Quick Harvest (All Sources)"
        self.actions = list(getattr(self, 'actions', [])) + [harvest_all_sources]
        
        # Add category-based actions (limit to avoid UI clutter)
        priority_categories = ['geoscience', 'government', 'transport', 'boundaries']
        for category in sorted(categories.keys()):
            if category in priority_categories:
                def make_category_action(cat, codes):
                    def category_harvest_action(modeladmin, request, queryset):
                        return self._execute_harvest_action(
                            modeladmin, request, queryset,
                            harvester_codes=codes,
                            operation_name=f"{cat.title()} Data"
                        )
                    # Make function names unique
                    category_harvest_action.__name__ = f'harvest_{cat}_data'
                    return category_harvest_action
                
                action_func = make_category_action(category, categories[category])
                action_func.short_description = f"📊 Harvest {category.replace('_', ' ').title()} Data"
                
                # Add to actions list
                self.actions.append(action_func)
        
        # Add custom selection action
        def harvest_custom_selection(modeladmin, request, queryset):
            """Harvest using custom harvester selection."""
            return self._execute_custom_harvest_action(modeladmin, request, queryset)
        
        harvest_custom_selection.short_description = "⚙️ Custom Harvester Selection"
        self.actions.append(harvest_custom_selection)
    
    def _execute_harvest_action(self, modeladmin, request, queryset, harvester_codes=None, operation_name="Custom"):
        """Execute harvest for selected regions with specified harvesters."""
        
        if not queryset.filter(is_active=True, enable_harvesting=True).exists():
            messages.error(request, "No active regions with harvesting enabled selected.")
            return
        
        # Get all harvesters if none specified
        if harvester_codes is None:
            registry = get_harvester_registry()
            harvester_codes = registry.get_harvester_codes()
        
        initiated_by = request.user.username if request.user.is_authenticated else 'admin'
        tasks_started = 0
        
        # Start harvest for each selected region
        for region in queryset.filter(is_active=True, enable_harvesting=True):
            try:
                task_result = start_harvest_task(
                    region=region,
                    harvesters=harvester_codes,
                    initiated_by=initiated_by
                )
                tasks_started += 1
                
                logger.info(f"Started {operation_name} harvest for region {region.name}")
                
            except Exception as e:
                logger.error(f"Failed to start harvest for region {region.name}: {e}")
                messages.error(request, f"Failed to start harvest for {region.name}: {str(e)}")
        
        if tasks_started > 0:
            harvester_names = ', '.join(harvester_codes) if len(harvester_codes) <= 3 else f"{len(harvester_codes)} harvesters"
            messages.success(
                request, 
                f"Started {operation_name} harvest for {tasks_started} region(s) using {harvester_names}. "
                f"Monitor progress in Regional Harvest Logs."
            )
        
        return HttpResponseRedirect(request.get_full_path())
    
    def _execute_custom_harvest_action(self, modeladmin, request, queryset):
        """Execute harvest with hierarchical harvester selection and optional country targeting."""
        
        # Get target type selection (new)
        target_type = request.POST.get('target_type', 'regions')
        
        if target_type == 'countries':
            # Handle country-based harvesting
            selected_countries = request.POST.getlist('countries')
            
            if not selected_countries:
                messages.error(request, "No countries selected. Please select at least one country for harvesting.")
                return
                
            # Convert country codes to list of strings
            country_codes = [country.upper() for country in selected_countries]
            
        else:
            # Handle region-based harvesting (existing logic)
            if not queryset.filter(is_active=True, enable_harvesting=True).exists():
                messages.error(request, "No active regions with harvesting enabled selected.")
                return
        
        # Get all available harvesters
        registry = get_harvester_registry()
        all_harvesters = registry.get_available_harvesters()
        selected_harvesters = []
        
        # Check individual harvester selections
        for harvester_code in all_harvesters.keys():
            field_name = f'harvester_{harvester_code}'
            if request.POST.get(field_name):
                selected_harvesters.append(harvester_code)
        
        # If no individual selections, check "Select All"
        if not selected_harvesters and request.POST.get('select_all_harvesters'):
            selected_harvesters = list(all_harvesters.keys())
        
        if not selected_harvesters:
            messages.error(request, "No harvesters selected. Please select at least one harvester.")
            return
        
        # Get operation parameters
        operation_type = request.POST.get('operation_type', 'full_harvest')
        try:
            max_results = int(request.POST.get('max_results', 1000))
        except (ValueError, TypeError):
            max_results = 1000
        
        initiated_by = request.user.username if request.user.is_authenticated else 'admin'
        tasks_started = 0
        
        if target_type == 'countries':
            # Country-based harvesting - single task with multiple countries
            try:
                # Import here to avoid circular imports
                from .tasks import harvest_region_task
                
                task_result = harvest_region_task.delay(
                    region_id=None,  # No region specified
                    countries=country_codes,  # Pass countries directly
                    harvester_codes=selected_harvesters,
                    operation_type=operation_type,
                    max_results=max_results,
                    initiated_by=initiated_by
                )
                tasks_started = 1
                
                logger.info(f"Started country-based harvest for {len(country_codes)} countries with {len(selected_harvesters)} harvesters")
                
                # Success message for country-based harvesting
                country_names = ', '.join(country_codes[:3])
                if len(country_codes) > 3:
                    country_names += f' and {len(country_codes) - 3} more'
                    
                harvester_count = len(selected_harvesters)
                harvester_names = ', '.join(selected_harvesters[:3])
                if harvester_count > 3:
                    harvester_names += f' and {harvester_count - 3} more'
                
                messages.success(
                    request,
                    f"Started {operation_type.replace('_', ' ')} harvest for {len(country_codes)} countries "
                    f"({country_names}) using {harvester_count} harvesters ({harvester_names}) "
                    f"with max {max_results} results each. Monitor progress in Regional Harvest Logs."
                )
                
            except Exception as e:
                logger.error(f"Failed to start country-based harvest: {e}")
                messages.error(request, f"Failed to start country-based harvest: {str(e)}")
                
        else:
            # Region-based harvesting (existing logic)
            for region in queryset.filter(is_active=True, enable_harvesting=True):
                try:
                    # Import here to avoid circular imports
                    from .tasks import harvest_region_task
                    
                    task_result = harvest_region_task.delay(
                        region_id=region.id,
                        harvester_codes=selected_harvesters,
                        operation_type=operation_type,
                        max_results=max_results,
                        initiated_by=initiated_by
                    )
                    tasks_started += 1
                    
                    logger.info(f"Started hierarchical harvest for region {region.name} with {len(selected_harvesters)} harvesters")
                    
                except Exception as e:
                    logger.error(f"Failed to start harvest for region {region.name}: {e}")
                    messages.error(request, f"Failed to start harvest for {region.name}: {str(e)}")
            
            # Success message for region-based harvesting
            if tasks_started > 0:
                harvester_count = len(selected_harvesters)
                harvester_names = ', '.join(selected_harvesters[:3])
                if harvester_count > 3:
                    harvester_names += f' and {harvester_count - 3} more'
                
                messages.success(
                    request,
                    f"Started {operation_type.replace('_', ' ')} harvest for {tasks_started} region(s) "
                    f"using {harvester_count} harvesters ({harvester_names}) with max {max_results} results each. "
                    f"Monitor progress in Regional Harvest Logs."
                )
        
        return HttpResponseRedirect(request.get_full_path())


# Inline admin classes for related models
class DatasetCoverageInline(admin.StackedInline):
    """Inline admin for dataset spatial coverage."""
    model = DatasetCoverage
    extra = 0
    max_num = 1
    fields = ['geometry', 'bbox', 'area_sqkm']
    readonly_fields = ['area_sqkm']


class DatasetEndpointInline(admin.TabularInline):
    """Inline admin for dataset endpoints."""
    model = DatasetEndpoint
    extra = 1
    fields = ['method', 'url', 'layer_name', 'formats_available', 'is_primary']
    formfield_overrides = {
        models.CharField: {'widget': TextInput(attrs={'size': '50'})},
    }


class DatasetUsageInline(admin.StackedInline):
    """Inline admin for dataset usage statistics."""
    model = DatasetUsage
    extra = 0
    max_num = 1
    fields = ['view_count', 'download_count', 'api_call_count', 'last_accessed']
    readonly_fields = ['last_accessed']


class DatasetMetadataInline(admin.StackedInline):
    """Inline admin for dataset metadata."""
    model = DatasetMetadata
    extra = 0
    max_num = 1
    fields = ['processing_level', 'platform', 'instruments', 'contact_info']


class DatasetCountryInline(admin.TabularInline):
    """Inline admin for dataset country coverage."""
    model = DatasetCountry
    extra = 1
    fields = ['country', 'coverage_percent']
    autocomplete_fields = ['country']
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('country')


class DatasetClassificationInline(admin.TabularInline):
    """Inline admin for dataset classifications."""
    model = DatasetClassification
    extra = 1
    fields = ['classification', 'confidence', 'is_primary']
    autocomplete_fields = ['classification']
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('classification')


# Main admin classes
@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    """Admin interface for the normalized Dataset model."""
    
    list_display = [
        'title', 'data_type', 'licensing', 'data_source',
        'is_active', 'is_public', 'quality_score', 'created_at'
    ]
    list_filter = [
        'data_type', 'licensing', 'is_active', 'is_public',
        'coordinate_system', 'created_at', 'data_source'
    ]
    search_fields = ['title', 'description', 'external_id']
    autocomplete_fields = ['data_source', 'primary_location', 'nearest_city']
    readonly_fields = ['id', 'created_at', 'updated_at', 'search_vector']
    
    fieldsets = [
        ('Basic Information', {
            'fields': ['id', 'title', 'description', 'data_source', 'external_id']
        }),
        ('Classification', {
            'fields': ['data_type', 'licensing', 'coordinate_system', 'resolution']
        }),
        ('Temporal Coverage', {
            'fields': ['temporal_start', 'temporal_end'],
            'classes': ['collapse']
        }),
        ('Quality Metrics', {
            'fields': ['quality_completeness', 'quality_accuracy', 'quality_currentness'],
            'classes': ['collapse']
        }),
        ('Geographic Context', {
            'fields': ['primary_location', 'nearest_city'],
            'classes': ['collapse']
        }),
        ('Status and Visibility', {
            'fields': ['is_active', 'is_public']
        }),
        ('System Fields', {
            'fields': ['search_vector', 'created_at', 'updated_at'],
            'classes': ['collapse']
        })
    ]
    
    inlines = [
        DatasetCoverageInline,
        DatasetEndpointInline, 
        DatasetUsageInline,
        DatasetMetadataInline,
        DatasetCountryInline,
        DatasetClassificationInline
    ]
    
    def quality_score(self, obj):
        """Calculate overall quality score for display."""
        scores = [obj.quality_completeness, obj.quality_accuracy, obj.quality_currentness]
        return round(sum(scores) / len(scores) * 100, 1) if all(s is not None for s in scores) else 'N/A'
    quality_score.short_description = 'Quality Score'
    quality_score.admin_order_field = 'quality_completeness'
    
    def get_queryset(self, request):
        """Optimise queries based on view type - lighter prefetch for list views."""
        # Check if this is the change view (edit form) vs list view
        resolver_match = getattr(request, 'resolver_match', None)
        view_name = getattr(resolver_match, 'view_name', '') if resolver_match else ''
        
        if 'change' in view_name:
            # Change view needs full related data for inline forms
            return Dataset.objects.with_related().with_location()
        else:
            # List view only needs data_source for list_display optimization
            return Dataset.objects.select_related('data_source')


@admin.register(Country)
class CountryAdmin(OSMGeoAdmin):
    """Admin interface for Country reference data."""
    
    list_display = ['name', 'alpha_3', 'alpha_2']
    list_filter = ['alpha_3']
    search_fields = ['name', 'alpha_3', 'alpha_2']
    ordering = ['name']
    
    fieldsets = [
        (None, {
            'fields': ['alpha_3', 'alpha_2', 'name']
        }),
        ('Spatial Data', {
            'fields': ['geometry'],
            'classes': ['collapse']
        })
    ]


@admin.register(DatasetCoverage)
class DatasetCoverageAdmin(OSMGeoAdmin):
    """Admin interface for dataset spatial coverage."""
    
    list_display = ['dataset', 'area_sqkm']
    search_fields = ['dataset__title']
    readonly_fields = ['area_sqkm']
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('dataset')


@admin.register(DatasetEndpoint)
class DatasetEndpointAdmin(admin.ModelAdmin):
    """Admin interface for dataset endpoints."""
    
    list_display = ['dataset', 'method', 'url', 'is_primary']
    list_filter = ['method', 'is_primary']
    search_fields = ['dataset__title', 'url', 'layer_name']
    autocomplete_fields = ['dataset']
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('dataset')


@admin.register(DatasetCountry)
class DatasetCountryAdmin(admin.ModelAdmin):
    """Admin interface for dataset country coverage."""
    
    list_display = ['dataset', 'country', 'coverage_percent']
    list_filter = ['country__alpha_3', 'coverage_percent']
    search_fields = ['dataset__title', 'country__name']
    autocomplete_fields = ['dataset', 'country']
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('dataset', 'country')


@admin.register(Classification)
class ClassificationAdmin(admin.ModelAdmin):
    """Admin interface for classification taxonomy."""
    
    list_display = ['label', 'scheme', 'code', 'parent', 'is_active']
    list_filter = ['scheme', 'is_active']
    search_fields = ['label', 'code', 'description']
    autocomplete_fields = ['parent']
    ordering = ['scheme', 'code']
    
    fieldsets = [
        (None, {
            'fields': ['code', 'label', 'scheme', 'description']
        }),
        ('Hierarchy', {
            'fields': ['parent', 'is_active']
        })
    ]


@admin.register(DatasetClassification)
class DatasetClassificationAdmin(admin.ModelAdmin):
    """Admin interface for dataset classifications."""
    
    list_display = ['dataset', 'classification', 'confidence', 'is_primary']
    list_filter = ['classification__scheme', 'is_primary', 'confidence']
    search_fields = ['dataset__title', 'classification__label']
    autocomplete_fields = ['dataset', 'classification']
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('dataset', 'classification')


@admin.register(DatasetUsage)
class DatasetUsageAdmin(admin.ModelAdmin):
    """Admin interface for dataset usage statistics."""
    
    list_display = ['dataset', 'view_count', 'download_count', 'api_call_count', 'last_accessed']
    list_filter = ['last_accessed']
    search_fields = ['dataset__title']
    readonly_fields = ['dataset', 'last_accessed']
    ordering = ['-last_accessed']
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('dataset')


@admin.register(DatasetMetadata)
class DatasetMetadataAdmin(admin.ModelAdmin):
    """Admin interface for dataset metadata."""
    
    list_display = ['dataset', 'processing_level', 'platform']
    list_filter = ['processing_level', 'platform']
    search_fields = ['dataset__title', 'platform']
    autocomplete_fields = ['dataset']
    
    fieldsets = [
        ('Technical Metadata', {
            'fields': ['dataset', 'processing_level', 'platform', 'instruments']
        }),
        ('Structured Metadata', {
            'fields': ['ogc_metadata', 'source_payload', 'lineage'],
            'classes': ['collapse']
        }),
        ('Contact Information', {
            'fields': ['contact_info', 'custom_fields'],
            'classes': ['collapse']
        })
    ]
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('dataset')


@admin.register(ProcessingLog)
class ProcessingLogAdmin(admin.ModelAdmin):
    """Admin interface for processing logs."""
    
    list_display = ['operation', 'dataset', 'created_at', 'short_message']
    list_filter = ['operation', 'created_at']
    search_fields = ['operation', 'dataset__title', 'message']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    
    def short_message(self, obj):
        """Show truncated message for list display."""
        return obj.message[:50] + '...' if obj.message and len(obj.message) > 50 else obj.message
    short_message.short_description = 'Message'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('dataset')


# Legacy and related model admin
class LegacyDatasetAdmin(admin.ModelAdmin):
    """Admin interface for legacy Dataset model - migration purposes only."""
    
    list_display = ['title', 'data_type', 'data_source', 'created_at']
    list_filter = ['data_type', 'data_source']
    search_fields = ['title', 'description']
    readonly_fields = ['created_at', 'updated_at']
    
    def has_add_permission(self, request):
        """Prevent adding new legacy datasets."""
        return False
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('data_source')


# Conditionally register LegacyDataset admin to reduce production clutter
# Only show in DEBUG mode or when SHOW_LEGACY_ADMIN setting is True
from django.conf import settings
if getattr(settings, 'DEBUG', False) or getattr(settings, 'SHOW_LEGACY_ADMIN', False):
    admin.site.register(LegacyDataset, LegacyDatasetAdmin)


@admin.register(GlobalGazetteer)
class GlobalGazetteerAdmin(OSMGeoAdmin):
    """Admin interface for GlobalGazetteer entries."""
    
    list_display = [
        'name', 'place_type', 'country_code', 'importance', 
        'search_tier', 'is_active'
    ]
    list_filter = [
        'place_type', 'country_code', 'search_tier', 'feature_class', 
        'is_active'
    ]
    search_fields = ['name', 'name_lower', 'display_name']
    readonly_fields = ['name_lower', 'geohash', 'created_at', 'updated_at']
    
    fieldsets = [
        ('Basic Information', {
            'fields': ['name', 'name_lower', 'display_name', 'place_type', 'place_class']
        }),
        ('Geographic Data', {
            'fields': ['coordinates', 'bbox_west', 'bbox_south', 'bbox_east', 'bbox_north']
        }),
        ('Administrative Hierarchy', {
            'fields': [
                'country_code', 'country_name', 'admin_level_1', 
                'admin_level_2', 'admin_level_3'
            ],
            'classes': ['collapse']
        }),
        ('Feature Classification', {
            'fields': ['feature_class', 'feature_code', 'search_tier'],
            'classes': ['collapse']
        }),
        ('Search Optimisation', {
            'fields': [
                'importance', 'population', 'buffer_km', 'geohash',
                'alternate_names', 'language_codes'
            ],
            'classes': ['collapse']
        }),
        ('System Fields', {
            'fields': [
                'data_source', 'external_id', 'confidence_score',
                'is_active', 'created_at', 'updated_at'
            ],
            'classes': ['collapse']
        })
    ]


@admin.register(DatasetAsset)
class DatasetAssetAdmin(admin.ModelAdmin):
    """Admin interface for dataset assets."""
    
    list_display = ['dataset', 'key', 'title', 'media_type', 'file_size']
    list_filter = ['media_type', 'key']
    search_fields = ['dataset__title', 'title', 'key']
    autocomplete_fields = ['dataset']


@admin.register(DatasetCollection)
class DatasetCollectionAdmin(admin.ModelAdmin):
    """Admin interface for dataset collections."""
    
    list_display = ['name', 'dataset_count', 'created_at']
    search_fields = ['name', 'description']
    filter_horizontal = ['datasets']
    
    def dataset_count(self, obj):
        """Show number of datasets in collection."""
        return obj.datasets.count()
    dataset_count.short_description = 'Dataset Count'


@admin.register(DatasetViewHistory)
class DatasetViewHistoryAdmin(admin.ModelAdmin):
    """Admin interface for dataset view history."""
    
    list_display = ['dataset', 'date', 'view_count', 'unique_viewers']
    list_filter = ['date']
    search_fields = ['dataset__title']
    readonly_fields = ['dataset', 'date']
    date_hierarchy = 'date'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('dataset')


# Regional Harvesting Admin
@admin.register(HarvestRegion)
class HarvestRegionAdmin(HarvestActionMixin, admin.ModelAdmin):
    """Admin interface for regional harvesting definitions."""
    
    # Enable selection counter for actions.js compatibility
    actions_selection_counter = True
    
    # Custom action form template
    action_form_template = "admin/datasets/harvestregion_action_form.html"
    
    list_display = [
        'name', 'code', 'region_type', 'country_count', 
        'is_active', 'enable_harvesting', 'created_at'
    ]
    list_filter = [
        'region_type', 'is_active', 'enable_harvesting', 
        'created_at', 'parent'
    ]
    search_fields = ['name', 'code', 'description']
    autocomplete_fields = ['parent']
    readonly_fields = ['id', 'created_at', 'updated_at']
    
    fieldsets = [
        ('Basic Information', {
            'fields': ['id', 'code', 'name', 'region_type', 'parent']
        }),
        ('Geographic Coverage', {
            'fields': [
                'bbox_north', 'bbox_south', 'bbox_east', 'bbox_west',
                'geometry'
            ],
            'classes': ['collapse']
        }),
        ('Countries', {
            'fields': ['country_codes'],
            'description': 'JSON list of ISO 3166-1 alpha-3 country codes'
        }),
        ('Configuration', {
            'fields': ['is_active', 'enable_harvesting']
        }),
        ('Metadata', {
            'fields': ['description', 'created_at', 'updated_at'],
            'classes': ['collapse']
        })
    ]
    
    def country_count(self, obj):
        """Display the number of countries in the region."""
        return obj.get_country_count()
    country_count.short_description = 'Countries'
    country_count.admin_order_field = 'country_codes'
    
    def get_queryset(self, request):
        """Optimise queries for list display."""
        return super().get_queryset(request).select_related('parent')

    def changelist_view(self, request, extra_context=None):
        """Override changelist view to ensure action form is always instantiated with country data."""
        # Create the action form instance to ensure country data is loaded
        if hasattr(self, 'action_form') and self.action_form:
            try:
                # Instantiate the form to trigger country loading
                form_instance = self.action_form()
                
                # Add form instance to extra context if not already there
                if extra_context is None:
                    extra_context = {}
                
                # Ensure the form has country data loaded
                if hasattr(form_instance, 'get_country_groups'):
                    country_groups = form_instance.get_country_groups()
                    logger.info(f"🔧 Admin changelist: Form has {len(country_groups)} country groups")
                    
                    # Add debugging context
                    extra_context['debug_form_instance'] = form_instance
                    extra_context['debug_country_groups_count'] = len(country_groups)
                else:
                    logger.warning("🚨 Admin changelist: Form missing get_country_groups method")
                    
            except Exception as e:
                logger.error(f"🚨 Admin changelist: Error instantiating action form: {e}")
        
        return super().changelist_view(request, extra_context)


class RegionalHarvestLogInline(admin.TabularInline):
    """Inline admin for recent harvest operations."""
    model = RegionalHarvestLog
    extra = 0
    max_num = 5
    fields = [
        'harvester_type', 'operation_type', 'status', 
        'datasets_updated', 'started_at', 'duration_display'
    ]
    readonly_fields = ['duration_display', 'started_at']
    ordering = ['-started_at']
    
    def duration_display(self, obj):
        """Show formatted duration."""
        return obj.get_duration_display()
    duration_display.short_description = 'Duration'
    
    def has_add_permission(self, request, obj=None):
        """Prevent manual addition of harvest logs."""
        return False


@admin.register(RegionalHarvestLog) 
class RegionalHarvestLogAdmin(admin.ModelAdmin):
    """Admin interface for regional harvest operation logs."""
    
    list_display = [
        'region', 'harvester_type', 'operation_type', 'status',
        'datasets_updated', 'datasets_failed', 'started_at', 'duration_display'
    ]
    list_filter = [
        'status', 'harvester_type', 'operation_type', 
        'started_at', 'region__region_type'
    ]
    search_fields = [
        'region__name', 'region__code', 'harvester_type', 
        'initiated_by', 'error_details'
    ]
    autocomplete_fields = ['region']
    readonly_fields = [
        'id', 'task_id', 'started_at', 'completed_at', 'duration_seconds',
        'duration_display', 'success_rate'
    ]
    date_hierarchy = 'started_at'
    
    fieldsets = [
        ('Operation Details', {
            'fields': [
                'id', 'task_id', 'region', 'harvester_type', 'operation_type',
                'status', 'initiated_by'
            ]
        }),
        ('Timing', {
            'fields': [
                'started_at', 'completed_at', 'duration_seconds', 'duration_display'
            ]
        }),
        ('Results', {
            'fields': [
                'datasets_discovered', 'datasets_updated', 'datasets_failed',
                'success_rate', 'countries_processed'
            ]
        }),
        ('Performance Metrics', {
            'fields': [
                'api_requests_made', 'data_processed_mb'
            ],
            'classes': ['collapse']
        }),
        ('Configuration', {
            'fields': ['harvest_config'],
            'classes': ['collapse'],
            'description': 'Harvester configuration used for this operation'
        }),
        ('Logging', {
            'fields': ['log_messages', 'error_details'],
            'classes': ['collapse']
        })
    ]
    
    def duration_display(self, obj):
        """Show formatted duration."""
        return obj.get_duration_display()
    duration_display.short_description = 'Duration'
    duration_display.admin_order_field = 'duration_seconds'
    
    def success_rate(self, obj):
        """Show success rate percentage."""
        rate = obj.success_rate
        if rate == 0:
            return '0%'
        return f'{rate}%'
    success_rate.short_description = 'Success Rate'
    
    def get_queryset(self, request):
        """Optimise queries for list display."""
        return super().get_queryset(request).select_related('region')
    
    def has_add_permission(self, request):
        """Prevent manual creation of harvest logs."""
        return False
    
    def has_delete_permission(self, request, obj=None):
        """Allow deletion of old logs for cleanup."""
        return request.user.is_superuser


# Add inline to HarvestRegion admin
HarvestRegionAdmin.inlines = [RegionalHarvestLogInline]


# Admin site customisation
admin.site.site_header = 'GIS Data Platform Administration'
admin.site.site_title = 'GIS Data Platform Admin'
admin.site.index_title = 'Welcome to GIS Data Platform Administration'
>>>>>>> origin/main
