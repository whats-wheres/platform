"""
Normalized database schema models for the GIS Data Platform.

This module contains the optimised, normalized database schema that replaces
the wide Dataset model structure. The design follows database normalization
principles and separates concerns for better performance and maintainability.
"""

from django.contrib.gis.db import models as gis_models
from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex, GistIndex
from django.contrib.postgres.search import SearchVectorField
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

import uuid
import json
from datetime import datetime


class Country(models.Model):
    """
    Reference table for ISO-3166-1 countries with spatial boundaries.
    
    This model provides standardised country information for dataset
    coverage assignment and geographic filtering.
    """
    
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        help_text=_("UUID identifier for the country")
    )
    alpha_2 = models.CharField(
        max_length=2, 
        unique=True, 
        null=True, 
        blank=True,
        help_text=_("ISO 3166-1 alpha-2 country code")
    )
    alpha_3 = models.CharField(
        max_length=3,
        unique=True,
        help_text=_("ISO 3166-1 alpha-3 country code")
    )
    name = models.CharField(
        max_length=200,
        help_text=_("Official country name in English")
    )
    geometry = gis_models.MultiPolygonField(
        null=True, 
        blank=True,
        help_text=_("Country boundary geometry"),
        srid=4326
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text=_("Timestamp when the country was created")
    )
    
    class Meta:
        db_table = 'country'
        verbose_name = _('Country')
        verbose_name_plural = _('Countries')
        ordering = ['name']
        indexes = [
            models.Index(fields=['alpha_3']),
            models.Index(fields=['alpha_2']),
            GistIndex(fields=['geometry']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.alpha_3})"


class DatasetQuerySet(models.QuerySet):
    """Custom QuerySet for Dataset with optimised related data prefetching."""
    
    def with_related(self):
        """Efficiently prefetch core related data. Excludes nullable FKs to avoid overhead."""
        return self.select_related(
            'coverage',
            'usage', 
            'metadata',
            'data_source'
        ).prefetch_related(
            'endpoints',
            'country_links__country',
            'classification_links__classification'
        )
    
    def with_location(self):
        """Add location-related FKs to the queryset. Use after with_related() if needed."""
        return self.select_related(
            'primary_location',
            'nearest_city'
        )
    
    def active(self):
        """Filter to only active datasets."""
        return self.filter(is_active=True)
    
    def public(self):
        """Filter to only public datasets."""
        return self.filter(is_public=True)
    
    def by_data_type(self, data_type):
        """Filter by data type."""
        return self.filter(data_type=data_type)
    
    def by_licensing(self, licensing):
        """Filter by licensing type."""
        return self.filter(licensing=licensing)

    def by_pricing(self, pricing):
        """Filter by pricing model."""
        return self.filter(pricing=pricing)

    def by_access_requirements(self, access_requirements):
        """Filter by access requirements."""
        return self.filter(access_requirements=access_requirements)

    def free_datasets(self):
        """Filter to only free datasets."""
        return self.filter(pricing='free')

    def no_registration_required(self):
        """Filter to datasets requiring no registration."""
        return self.filter(access_requirements='none')
    
    def within_bbox(self, west, south, east, north):
        """Filter datasets within bounding box coordinates."""
        from django.contrib.gis.geos import Polygon
        bbox = Polygon.from_bbox((west, south, east, north))
        bbox.srid = 4326  # Ensure SRID is set to WGS84
        return self.filter(coverage__bbox__intersects=bbox)
    
    def within_temporal_range(self, start=None, end=None):
        """Filter datasets within temporal range."""
        queryset = self
        if start:
            queryset = queryset.filter(
                models.Q(temporal_end__gte=start) | models.Q(temporal_end__isnull=True)
            )
        if end:
            queryset = queryset.filter(
                models.Q(temporal_start__lte=end) | models.Q(temporal_start__isnull=True)
            )
        return queryset


class DatasetManager(models.Manager):
    """Custom Manager for Dataset with helper methods."""
    
    def get_queryset(self):
        return DatasetQuerySet(self.model, using=self._db)
    
    def with_related(self):
        """Get datasets with all related data prefetched."""
        return self.get_queryset().with_related()

    
    def with_location(self):
        """Get datasets with location-related data prefetched."""
        return self.get_queryset().with_location()
    
    def active(self):
        """Get only active datasets."""
        return self.get_queryset().active()
    
    def public(self):
        """Get only public datasets."""
        return self.get_queryset().public()
    
    def increment_view_count(self, dataset_id):
        """Atomically increment view count for a dataset."""
        from django.db import transaction, IntegrityError
        import time
        
        max_retries = 3
        retry_delay = 0.001  # 1ms
        
        for attempt in range(max_retries):
            try:
                with transaction.atomic():
                    # Try get_or_create with retry logic for race conditions
                    try:
                        usage, created = DatasetUsage.objects.get_or_create(
                            dataset_id=dataset_id,
                            defaults={'view_count': 0}
                        )
                    except IntegrityError:
                        # Race condition occurred, fetch existing record
                        usage = DatasetUsage.objects.get(dataset_id=dataset_id)
                    
                    # Increment view count atomically
                    DatasetUsage.objects.filter(
                        dataset_id=dataset_id
                    ).update(
                        view_count=models.F('view_count') + 1,
                        last_accessed=models.functions.Now()
                    )
                    
                    # Fetch and return the updated value
                    usage.refresh_from_db(fields=['view_count'])
                    return usage.view_count
                    
            except IntegrityError as e:
                if attempt == max_retries - 1:
                    raise e
                time.sleep(retry_delay * (2 ** attempt))  # Exponential backoff
    
    def increment_download_count(self, dataset_id):
        """Atomically increment download count for a dataset."""
        from django.db import transaction, IntegrityError
        import time
        
        max_retries = 3
        retry_delay = 0.001  # 1ms
        
        for attempt in range(max_retries):
            try:
                with transaction.atomic():
                    # Try get_or_create with retry logic for race conditions
                    try:
                        usage, created = DatasetUsage.objects.get_or_create(
                            dataset_id=dataset_id,
                            defaults={'download_count': 0}
                        )
                    except IntegrityError:
                        # Race condition occurred, fetch existing record
                        usage = DatasetUsage.objects.get(dataset_id=dataset_id)
                    
                    # Increment download count atomically
                    DatasetUsage.objects.filter(
                        dataset_id=dataset_id
                    ).update(
                        download_count=models.F('download_count') + 1,
                        last_accessed=models.functions.Now()
                    )
                    
                    # Fetch and return the updated value
                    usage.refresh_from_db(fields=['download_count'])
                    return usage.download_count
                    
            except IntegrityError as e:
                if attempt == max_retries - 1:
                    raise e
                time.sleep(retry_delay * (2 ** attempt))  # Exponential backoff


class Dataset(models.Model):
    """
    Core dataset information with essential fields only.
    
    This is the main dataset table containing only core, frequently-accessed
    fields. Related data is stored in separate tables for performance.
    """
    
    DATA_TYPE_CHOICES = [
        ('raster', _('Raster')),
        ('vector', _('Vector')),
        ('tabular', _('Tabular')),
        ('point_cloud', _('Point Cloud')),
        ('mesh', _('Mesh')),
        ('timeseries', _('Time Series')),
    ]
    
    LICENSING_CHOICES = [
        ('unknown', _('Unknown')),
        ('public_domain', _('Public Domain')),
        ('cc_by', _('Creative Commons BY')),
        ('cc_by_sa', _('Creative Commons BY-SA')),
        ('open_government', _('Open Government Licence')),
        ('proprietary', _('Proprietary License')),
        # Legacy values for backward compatibility during migration
        ('open_attribution', _('Open - Attribution Required')),
        ('open_registration', _('Open - Registration Required')),
        ('commercial', _('Commercial Licence')),
        ('restricted', _('Restricted Access')),
        ('academic_only', _('Academic Use Only')),
        ('open', _('Open Data')),
    ]

    PRICING_CHOICES = [
        ('unknown', _('Unknown')),
        ('free', _('Free')),
        ('paid', _('Paid')),
        ('freemium', _('Freemium')),
        ('subscription', _('Subscription')),
    ]

    ACCESS_REQUIREMENTS_CHOICES = [
        ('unknown', _('Unknown')),
        ('none', _('No Requirements')),
        ('registration', _('Registration Required')),
        ('approval', _('Approval Required')),
        ('authentication', _('Login Required')),
    ]
    
    COORDINATE_SYSTEM_CHOICES = [
        ('EPSG:4326', _('WGS84 Geographic')),
        ('EPSG:3857', _('Web Mercator')),
        ('EPSG:27700', _('British National Grid')),
        ('EPSG:32630', _('UTM Zone 30N')),
        ('EPSG:32631', _('UTM Zone 31N')),
    ]

    VECTOR_TYPES = [
        ('points', _('Points/Markers')),
        ('lines', _('Lines/Polylines')),
        ('polygons', _('Polygons/Areas')),
        ('multigeometry', _('Mixed Geometry')),
    ]

    OS_PRODUCT_CATEGORIES = [
        ('location-addressing', _('Location & Addressing')),
        ('base-mapping', _('Base Mapping')),
        ('transport-infrastructure', _('Transport & Infrastructure')),
        ('natural-features', _('Natural Features')),
        ('linked-data-technical', _('Linked Data & Technical')),
        ('geoscience-bgs', _('Geoscience (BGS Partnership)')),
        ('other', _('Other')),
    ]
    
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text=_("Unique dataset identifier")
    )
    title = models.CharField(
        max_length=255,
        db_index=True,
        help_text=_("Dataset title for display and search")
    )
    description = models.TextField(
        help_text=_("Detailed description of the dataset content")
    )
    data_source = models.ForeignKey(
        'core.DataSource',
        on_delete=models.CASCADE,
        help_text=_("External data source providing this dataset")
    )
    external_id = models.CharField(
        max_length=255,
        help_text=_("Original identifier from the data source")
    )
    data_type = models.CharField(
        max_length=20,
        choices=DATA_TYPE_CHOICES,
        db_index=True,
        help_text=_("Primary data structure type")
    )
    licensing = models.CharField(
        max_length=30,
        choices=LICENSING_CHOICES,
        default='unknown',
        db_index=True,
        help_text=_("Legal framework and usage terms")
    )
    pricing = models.CharField(
        max_length=20,
        choices=PRICING_CHOICES,
        default='unknown',
        db_index=True,
        help_text=_("Cost model for accessing the dataset")
    )
    access_requirements = models.CharField(
        max_length=20,
        choices=ACCESS_REQUIREMENTS_CHOICES,
        default='unknown',
        db_index=True,
        help_text=_("Authentication or registration requirements")
    )
    registration_required = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether access requires user registration or sign-up [DEPRECATED: use access_requirements]")
    )
    os_product_category = models.CharField(
        max_length=50,
        choices=OS_PRODUCT_CATEGORIES,
        blank=True,
        db_index=True,
        help_text=_("Ordnance Survey product category for hierarchical filtering")
    )
    temporal_start = models.DateTimeField(
        null=True, 
        blank=True,
        help_text=_("Start of temporal coverage")
    )
    temporal_end = models.DateTimeField(
        null=True, 
        blank=True,
        help_text=_("End of temporal coverage")
    )
    coordinate_system = models.CharField(
        max_length=20,
        choices=COORDINATE_SYSTEM_CHOICES,
        default='EPSG:4326',
        help_text=_("Spatial reference system")
    )
    resolution = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        help_text=_("Spatial resolution (e.g., '30m', '1:50000')")
    )
    scale_denominator = models.IntegerField(
        null=True,
        blank=True,
        help_text=_("Map scale denominator (e.g., 25000 for 1:25000)")
    )
    vector_type = models.CharField(
        max_length=20,
        choices=VECTOR_TYPES,
        blank=True,
        help_text=_("Vector geometry type for vector datasets")
    )
    search_vector = SearchVectorField(
        null=True,
        help_text=_("Full-text search vector (auto-generated)")
    )
    quality_completeness = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)],
        default=1.0,
        help_text=_("Data completeness score (0-1)")
    )
    quality_accuracy = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)],
        default=1.0,
        help_text=_("Data accuracy score (0-1)")
    )
    quality_currentness = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)],
        default=1.0,
        help_text=_("Data currentness score (0-1)")
    )
    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether dataset is currently available")
    )
    is_public = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether dataset is publicly accessible")
    )

    # Preview Images
    preview_thumbnail = models.ImageField(
        upload_to='dataset_previews/thumbnails/',
        null=True,
        blank=True,
        help_text=_("80x80px thumbnail preview image for cards")
    )
    preview_small = models.ImageField(
        upload_to='dataset_previews/small/',
        null=True,
        blank=True,
        help_text=_("128x128px small preview image for detail views")
    )
    preview_medium = models.ImageField(
        upload_to='dataset_previews/medium/',
        null=True,
        blank=True,
        help_text=_("256x256px medium preview image for modals")
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text=_("Record creation timestamp")
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text=_("Record last modification timestamp")
    )
    
    # Optional GlobalGazetteer foreign keys for location context
    # Note: db_index=False because indexes are created manually with CONCURRENTLY in migration
    primary_location = models.ForeignKey(
        'datasets.GlobalGazetteer',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='primary_datasets',
        db_index=False,  # Prevent auto-index creation
        help_text=_("Primary geographic location context")
    )
    nearest_city = models.ForeignKey(
        'datasets.GlobalGazetteer',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nearby_datasets',
        db_index=False,  # Prevent auto-index creation
        help_text=_("Nearest major city for geographic context")
    )
    
    # Custom managers
    objects = DatasetManager()
    all_objects = models.Manager()  # Standard manager for migrations
    
    class Meta:
        db_table = 'dataset'
        verbose_name = _('Dataset')
        verbose_name_plural = _('Datasets')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['data_source', 'external_id']),
            models.Index(fields=['data_type', 'licensing']),
            models.Index(fields=['temporal_start', 'temporal_end']),
            models.Index(fields=['is_active', 'is_public']),
            # Note: primary_location and nearest_city indexes are created manually with CONCURRENTLY in migration
            GinIndex(fields=['search_vector']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['data_source', 'external_id'],
                name='unique_dataset_per_source'
            ),
            models.CheckConstraint(
                check=models.Q(temporal_end__gte=models.F('temporal_start')) | 
                      models.Q(temporal_end__isnull=True) |
                      models.Q(temporal_start__isnull=True),
                name='valid_temporal_range'
            ),
        ]
    
    def __str__(self):
        return self.title
    
    # Backward compatibility properties
    @property
    def geometry(self):
        """Return geometry from coverage model for compatibility."""
        return getattr(self.coverage, 'geometry', None) if hasattr(self, 'coverage') else None
    
    @property
    def bbox(self):
        """Return bounding box as [west, south, east, north] list for compatibility."""
        if hasattr(self, 'coverage') and self.coverage and self.coverage.bbox:
            bbox_geom = self.coverage.bbox
            extent = bbox_geom.extent  # Returns (xmin, ymin, xmax, ymax)
            return [extent[0], extent[1], extent[2], extent[3]]  # [west, south, east, north]
        return None
    
    @property
    def geojson_footprint(self):
        """Return simplified geometry as GeoJSON for map display."""
        if hasattr(self, 'coverage') and self.coverage and self.coverage.geometry:
            return {
                "type": "Feature",
                "properties": {
                    "id": str(self.id),
                    "title": self.title,
                    "data_type": self.data_type,
                    "licensing": self.licensing,
                    "source": getattr(self.data_source, 'name', str(self.data_source)),
                },
                "geometry": json.loads(self.coverage.geometry.geojson)
            }
        return None
    
    def increment_view_count(self):
        """
        Increment the view count for analytics.
        Uses the manager method to ensure proper handling.
        """
        return Dataset.objects.increment_view_count(self.id)
    
    def increment_download_count(self):
        """
        Increment the download count for analytics.
        Uses the manager method to ensure proper handling.
        """
        return Dataset.objects.increment_download_count(self.id)
    
    def _log_deprecation_usage(self, property_name, replacement):
        """Helper method to handle deprecation warnings and optional logging."""
        import warnings
        from django.conf import settings
        
        message = f"Dataset.{property_name} is deprecated. Use {replacement} instead."
        warnings.warn(message, DeprecationWarning, stacklevel=3)
        
        # Optional logging when DATASET_DEPRECATION_LOG setting is enabled
        if getattr(settings, 'DATASET_DEPRECATION_LOG', False):
            import logging
            logger = logging.getLogger('datasets.deprecation')
            logger.warning(
                "Deprecated Dataset property accessed",
                extra={
                    'property_name': property_name,
                    'replacement': replacement,
                    'dataset_id': str(self.id),
                    'dataset_title': self.title
                }
            )
    
    # Legacy compatibility properties - DEPRECATED, will be removed in future versions
    @property 
    def themes(self):
        """DEPRECATED: Use classification_links instead. Returns empty list for compatibility."""
        self._log_deprecation_usage('themes', 'classification_links')
        return []
    
    @property
    def semantic_tags(self):
        """DEPRECATED: Use classification_links instead. Returns empty list for compatibility."""
        self._log_deprecation_usage('semantic_tags', 'classification_links')
        return []
    
    @property
    def feature_types(self):
        """DEPRECATED: Use classification_links instead. Returns empty list for compatibility."""
        self._log_deprecation_usage('feature_types', 'classification_links')
        return []
    
    @property
    def countries_covered(self):
        """DEPRECATED: Use country_links instead. Returns list of alpha-3 codes for compatibility."""
        self._log_deprecation_usage('countries_covered', 'country_links')
        try:
            return [link.country.code for link in self.country_links.select_related('country').all()]
        except:
            return []
    
    @property
    def bbox_west(self):
        """DEPRECATED: Use coverage.bbox instead. Returns west coordinate if available."""
        self._log_deprecation_usage('bbox_west', 'coverage.bbox')
        bbox = self.bbox
        return bbox[0] if bbox else None
    
    @property
    def bbox_south(self):
        """DEPRECATED: Use coverage.bbox instead. Returns south coordinate if available."""
        self._log_deprecation_usage('bbox_south', 'coverage.bbox')
        bbox = self.bbox
        return bbox[1] if bbox else None
    
    @property
    def bbox_east(self):
        """DEPRECATED: Use coverage.bbox instead. Returns east coordinate if available."""
        self._log_deprecation_usage('bbox_east', 'coverage.bbox')
        bbox = self.bbox
        return bbox[2] if bbox else None
    
    @property
    def bbox_north(self):
        """DEPRECATED: Use coverage.bbox instead. Returns north coordinate if available."""
        self._log_deprecation_usage('bbox_north', 'coverage.bbox')
        bbox = self.bbox
        return bbox[3] if bbox else None
    
    @property
    def view_count(self):
        """DEPRECATED: Use usage.view_count instead. Returns current view count."""
        self._log_deprecation_usage('view_count', 'usage.view_count')
        try:
            return getattr(self.usage, 'view_count', 0) if hasattr(self, 'usage') else 0
        except:
            return 0
    
    @property
    def download_count(self):
        """DEPRECATED: Use usage.download_count instead. Returns current download count."""
        self._log_deprecation_usage('download_count', 'usage.download_count')
        try:
            return getattr(self.usage, 'download_count', 0) if hasattr(self, 'usage') else 0
        except:
            return 0
    
    @property
    def keywords(self):
        """DEPRECATED: Use metadata.keywords instead. Returns empty list for compatibility."""
        self._log_deprecation_usage('keywords', 'metadata.keywords')
        try:
            return getattr(self.metadata, 'keywords', []) if hasattr(self, 'metadata') and self.metadata else []
        except:
            return []
    
    @property
    def topic_categories(self):
        """DEPRECATED: Use classification_links instead. Returns empty list for compatibility."""
        self._log_deprecation_usage('topic_categories', 'classification_links')
        try:
            # Try to get topic categories from classification links
            topic_classifications = self.classification_links.filter(
                classification__category='topic'
            ).select_related('classification').all()
            return [link.classification.name for link in topic_classifications]
        except:
            return []
    
    @property
    def inspire_themes(self):
        """DEPRECATED: Use classification_links instead. Returns empty list for compatibility."""
        self._log_deprecation_usage('inspire_themes', 'classification_links')
        try:
            # Try to get INSPIRE themes from classification links
            inspire_classifications = self.classification_links.filter(
                classification__category='inspire'
            ).select_related('classification').all()
            return [link.classification.name for link in inspire_classifications]
        except:
            return []
    
    @property
    def purpose(self):
        """DEPRECATED: Use metadata.purpose instead. Returns empty string for compatibility."""
        self._log_deprecation_usage('purpose', 'metadata.purpose')
        try:
            return getattr(self.metadata, 'purpose', '') if hasattr(self, 'metadata') and self.metadata else ''
        except:
            return ''
    
    @property
    def lineage_statement(self):
        """DEPRECATED: Use metadata.lineage_statement instead. Returns empty string for compatibility."""
        self._log_deprecation_usage('lineage_statement', 'metadata.lineage_statement')
        try:
            return getattr(self.metadata, 'lineage_statement', '') if hasattr(self, 'metadata') and self.metadata else ''
        except:
            return ''
    
    @property
    def platform(self):
        """DEPRECATED: Use metadata.platform instead. Returns empty string for compatibility."""
        self._log_deprecation_usage('platform', 'metadata.platform')
        try:
            return getattr(self.metadata, 'platform', '') if hasattr(self, 'metadata') and self.metadata else ''
        except:
            return ''
    
    @property
    def instruments(self):
        """DEPRECATED: Use metadata.instruments instead. Returns empty list for compatibility."""
        self._log_deprecation_usage('instruments', 'metadata.instruments')
        try:
            return getattr(self.metadata, 'instruments', []) if hasattr(self, 'metadata') and self.metadata else []
        except:
            return []
    
    @property
    def contact_organisation(self):
        """DEPRECATED: Use metadata.contact_organisation instead. Returns empty string for compatibility."""
        self._log_deprecation_usage('contact_organisation', 'metadata.contact_organisation')
        try:
            return getattr(self.metadata, 'contact_organisation', '') if hasattr(self, 'metadata') and self.metadata else ''
        except:
            return ''
    
    
    @property
    def is_available(self):
        """DEPRECATED: Use is_active instead. Returns is_active value for compatibility."""
        self._log_deprecation_usage('is_available', 'is_active')
        return self.is_active
    
    @property
    def quality_score(self):
        """DEPRECATED: Returns overall quality score derived from quality metrics."""
        self._log_deprecation_usage('quality_score', 'quality_completeness, quality_accuracy, quality_currentness')
        try:
            # Calculate average of quality metrics as percentage
            avg_quality = (self.quality_completeness + self.quality_accuracy + self.quality_currentness) / 3
            return float(avg_quality * 100)  # Convert to percentage
        except:
            return 0.0


class DatasetCoverage(models.Model):
    """
    Spatial coverage information for datasets.
    
    Separated from core Dataset model for performance optimisation
    of spatial queries and geometry storage.
    """
    
    dataset = models.OneToOneField(
        Dataset,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name='coverage',
        help_text=_("Associated dataset")
    )
    geometry = gis_models.GeometryField(
        help_text=_("Precise spatial coverage geometry"),
        srid=4326
    )
    bbox = gis_models.PolygonField(
        help_text=_("Bounding box for quick spatial filtering"),
        srid=4326
    )
    area_sqkm = models.DecimalField(
        max_digits=15,
        decimal_places=6,
        null=True,
        help_text=_("Coverage area in square kilometres (auto-calculated)")
    )
    accuracy_meters = models.FloatField(
        null=True,
        blank=True,
        help_text=_("Positional accuracy in metres")
    )
    
    class Meta:
        db_table = 'dataset_coverage'
        verbose_name = _('Dataset Coverage')
        verbose_name_plural = _('Dataset Coverages')
        indexes = [
            GistIndex(fields=['geometry']),
            GistIndex(fields=['bbox']),
            models.Index(fields=['area_sqkm']),
        ]
    
    def __str__(self):
        return f"Coverage for {self.dataset.title}"


class DatasetEndpoint(models.Model):
    """
    Access methods and endpoints for datasets.
    
    Stores URLs and technical details for accessing dataset content
    through various protocols and services.
    """
    
    METHOD_CHOICES = [
        ('wms', _('Web Map Service (WMS)')),
        ('wfs', _('Web Feature Service (WFS)')),
        ('wcs', _('Web Coverage Service (WCS)')),
        ('wmts', _('Web Map Tile Service (WMTS)')),
        ('api', _('REST API')),
        ('download', _('Direct Download')),
        ('ftp', _('FTP Access')),
        ('ogcapi', _('OGC API')),
    ]
    
    dataset = models.ForeignKey(
        Dataset,
        on_delete=models.CASCADE,
        related_name='endpoints',
        help_text=_("Associated dataset")
    )
    method = models.CharField(
        max_length=20,
        choices=METHOD_CHOICES,
        help_text=_("Access method or protocol")
    )
    url = models.URLField(
        max_length=500,
        help_text=_("Service endpoint URL")
    )
    layer_name = models.CharField(
        max_length=100,
        null=True, 
        blank=True,
        help_text=_("Layer or resource name within the service")
    )
    formats_available = ArrayField(
        models.CharField(max_length=50),  # Increased from 20 to accommodate human-readable names
        default=list,
        help_text=_("Available data formats (e.g., GeoTIFF, Shapefile)")
    )
    is_primary = models.BooleanField(
        default=False,
        help_text=_("Whether this is the primary access method")
    )

    # Format verification fields
    VERIFICATION_STATUS_CHOICES = [
        ('pending', _('Verification Pending')),
        ('verified', _('Successfully Verified')),
        ('failed', _('Verification Failed')),
        ('skipped', _('Verification Skipped')),
    ]

    verification_status = models.CharField(
        max_length=20,
        choices=VERIFICATION_STATUS_CHOICES,
        default='pending',
        help_text=_("Status of format verification for this endpoint")
    )
    last_verified = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Last time this endpoint was verified")
    )
    verification_error = models.TextField(
        blank=True,
        help_text=_("Error message from last verification attempt")
    )
    verified_formats = models.JSONField(
        default=list,
        help_text=_("Formats that were actually verified to be available")
    )
    verification_response_time_ms = models.IntegerField(
        null=True,
        blank=True,
        help_text=_("Response time in milliseconds during verification")
    )

    class Meta:
        db_table = 'dataset_endpoint'
        verbose_name = _('Dataset Endpoint')
        verbose_name_plural = _('Dataset Endpoints')
        ordering = ['-is_primary', 'method']
        indexes = [
            models.Index(fields=['dataset', 'method']),
            models.Index(fields=['is_primary']),
            models.Index(fields=['verification_status'], name='ds_endpoint_verify_status_idx'),
            models.Index(fields=['last_verified'], name='ds_endpoint_last_verify_idx'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['dataset', 'method', 'url'],
                name='unique_endpoint_per_dataset'
            ),
        ]
    
    def __str__(self):
        return f"{self.get_method_display()} - {self.dataset.title}"

    def update_verification_status(self, verification_result):
        """
        Update verification status based on VerificationResult.

        Args:
            verification_result: VerificationResult instance from format verification
        """
        from django.utils import timezone

        self.verification_status = 'verified' if verification_result.success else 'failed'
        self.last_verified = timezone.now()
        self.verification_error = verification_result.error_message or ''
        self.verified_formats = verification_result.verified_formats
        self.verification_response_time_ms = verification_result.response_time_ms

        self.save(update_fields=[
            'verification_status', 'last_verified', 'verification_error',
            'verified_formats', 'verification_response_time_ms'
        ])

    @property
    def needs_verification(self):
        """Check if this endpoint needs verification."""
        return self.verification_status == 'pending'

    @property
    def verification_age_days(self):
        """Get age of verification in days."""
        if not self.last_verified:
            return None

        from django.utils import timezone
        return (timezone.now() - self.last_verified).days


class DatasetCountry(models.Model):
    """
    Many-to-many relationship between datasets and countries.
    
    Stores the geographic coverage of datasets by country with
    percentage coverage information.
    """
    
    dataset = models.ForeignKey(
        Dataset,
        on_delete=models.CASCADE,
        related_name='country_links',
        help_text=_("Associated dataset")
    )
    country = models.ForeignKey(
        Country,
        on_delete=models.CASCADE,
        help_text=_("Country covered by the dataset")
    )
    coverage_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)],
        help_text=_("Percentage of country covered by dataset")
    )
    
    class Meta:
        db_table = 'dataset_country'
        verbose_name = _('Dataset Country Coverage')
        verbose_name_plural = _('Dataset Country Coverage')
        indexes = [
            models.Index(fields=['dataset']),
            models.Index(fields=['country']),
            models.Index(fields=['coverage_percent']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['dataset', 'country'],
                name='unique_dataset_country'
            ),
        ]
    
    def __str__(self):
        return f"{self.dataset.title} - {self.country.name} ({self.coverage_percent}%)"


class Classification(models.Model):
    """
    Unified taxonomy and classification system.
    
    Replaces the various ArrayFields with a controlled vocabulary
    supporting hierarchical relationships and multiple classification schemes.
    """
    
    SCHEME_CHOICES = [
        ('iso_19115', _('ISO 19115 Topic Category')),
        ('inspire', _('INSPIRE Theme')),
        ('theme', _('Semantic Theme')),
        ('tag', _('Descriptive Tag')),
        ('domain', _('Domain-specific Classification')),
    ]
    
    code = models.CharField(
        max_length=50,
        help_text=_("Classification code or identifier")
    )
    label = models.CharField(
        max_length=100,
        help_text=_("Human-readable label")
    )
    scheme = models.CharField(
        max_length=20,
        choices=SCHEME_CHOICES,
        help_text=_("Classification scheme or vocabulary")
    )
    description = models.TextField(
        null=True, 
        blank=True,
        help_text=_("Detailed description of the classification")
    )
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True, 
        blank=True,
        related_name='children',
        help_text=_("Parent classification for hierarchical schemes")
    )
    is_active = models.BooleanField(
        default=True,
        help_text=_("Whether classification is currently in use")
    )
    
    class Meta:
        db_table = 'classification'
        verbose_name = _('Classification')
        verbose_name_plural = _('Classifications')
        ordering = ['scheme', 'code']
        indexes = [
            models.Index(fields=['scheme', 'code']),
            models.Index(fields=['parent']),
            models.Index(fields=['is_active']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['scheme', 'code'],
                name='unique_classification_code'
            ),
        ]
    
    def __str__(self):
        return f"{self.get_scheme_display()}: {self.label}"


class DatasetClassification(models.Model):
    """
    Many-to-many relationship between datasets and classifications.
    
    Allows datasets to be associated with multiple classification
    terms across different vocabulary schemes.
    """
    
    dataset = models.ForeignKey(
        Dataset,
        on_delete=models.CASCADE,
        related_name='classification_links',
        help_text=_("Associated dataset")
    )
    classification = models.ForeignKey(
        Classification,
        on_delete=models.CASCADE,
        help_text=_("Applied classification term")
    )
    confidence = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)],
        default=1.0,
        help_text=_("Confidence in classification assignment (0-1)")
    )
    is_primary = models.BooleanField(
        default=False,
        help_text=_("Whether this is a primary classification for the dataset")
    )
    
    class Meta:
        db_table = 'dataset_classification'
        verbose_name = _('Dataset Classification')
        verbose_name_plural = _('Dataset Classifications')
        indexes = [
            models.Index(fields=['dataset']),
            models.Index(fields=['classification']),
            models.Index(fields=['is_primary']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['dataset', 'classification'],
                name='unique_dataset_classification'
            ),
        ]
    
    def __str__(self):
        return f"{self.dataset.title} - {self.classification.label}"


class DatasetUsage(models.Model):
    """
    Dataset usage statistics and metrics.
    
    Separated from core Dataset model to avoid frequent updates
    affecting the main table and its indexes.
    """
    
    dataset = models.OneToOneField(
        Dataset,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name='usage',
        help_text=_("Associated dataset")
    )
    view_count = models.PositiveIntegerField(
        default=0,
        help_text=_("Total number of dataset views")
    )
    download_count = models.PositiveIntegerField(
        default=0,
        help_text=_("Total number of downloads")
    )
    api_call_count = models.PositiveIntegerField(
        default=0,
        help_text=_("Total number of API requests")
    )
    last_accessed = models.DateTimeField(
        null=True, 
        blank=True,
        help_text=_("Most recent access timestamp")
    )
    daily_stats = models.JSONField(
        default=dict,
        help_text=_("Daily usage statistics (rolling 30 days)")
    )
    
    class Meta:
        db_table = 'dataset_usage'
        verbose_name = _('Dataset Usage')
        verbose_name_plural = _('Dataset Usage')
        indexes = [
            models.Index(fields=['view_count']),
            models.Index(fields=['download_count']),
            models.Index(fields=['last_accessed']),
        ]
    
    def __str__(self):
        return f"Usage stats for {self.dataset.title}"


class DatasetMetadata(models.Model):
    """
    Provider-specific metadata and technical details.
    
    Uses JSONB fields for flexible storage of varying metadata
    structures from different data providers.
    """
    
    dataset = models.OneToOneField(
        Dataset,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name='metadata',
        help_text=_("Associated dataset")
    )
    ogc_metadata = models.JSONField(
        default=dict,
        help_text=_("OGC-compliant metadata (ISO 19139, Dublin Core, etc.)")
    )
    source_payload = models.JSONField(
        default=dict,
        help_text=_("Original metadata from data source")
    )
    lineage = models.JSONField(
        default=dict,
        help_text=_("Data processing history and provenance")
    )
    processing_level = models.CharField(
        max_length=50,
        null=True, 
        blank=True,
        help_text=_("Data processing level (e.g., L1A, L2, etc.)")
    )
    platform = models.CharField(
        max_length=100,
        null=True, 
        blank=True,
        help_text=_("Acquisition platform (satellite, aircraft, ground)")
    )
    instruments = ArrayField(
        models.CharField(max_length=50),
        default=list,
        help_text=_("Sensors or instruments used for data collection")
    )
    contact_info = models.JSONField(
        default=dict,
        help_text=_("Contact information for data provider")
    )
    custom_fields = models.JSONField(
        default=dict,
        help_text=_("Additional provider-specific metadata fields")
    )
    
    class Meta:
        db_table = 'dataset_metadata'
        verbose_name = _('Dataset Metadata')
        verbose_name_plural = _('Dataset Metadata')
        indexes = [
            GinIndex(fields=['ogc_metadata']),
            GinIndex(fields=['source_payload']),
            models.Index(fields=['processing_level']),
            models.Index(fields=['platform']),
        ]
    
    def __str__(self):
        return f"Metadata for {self.dataset.title}"


class ProcessingLog(models.Model):
    """
    Processing log for monitoring automated functions and migrations.
    
    Used by SQL functions and management commands to track operations,
    errors, and other processing events.
    """
    
    operation = models.CharField(
        max_length=50,
        help_text=_("Operation or process name")
    )
    dataset = models.ForeignKey(
        Dataset,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        help_text=_("Related dataset (if applicable)")
    )
    message = models.TextField(
        null=True,
        blank=True,
        help_text=_("Log message or error details")
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text=_("Log entry timestamp")
    )
    
    class Meta:
        db_table = 'processing_log'
        verbose_name = _('Processing Log')
        verbose_name_plural = _('Processing Logs')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['operation']),
            models.Index(fields=['dataset']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"{self.operation} - {self.created_at}"
