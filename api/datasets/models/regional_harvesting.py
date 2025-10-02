"""
Regional Harvesting Models

Database models for managing regional harvesting operations, including
regional definitions based on UN M49 standards and harvest operation logging.
"""

from django.db import models
from django.contrib.gis.db import models as gis_models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
import uuid


class HarvestRegion(models.Model):
    """
    Regional definitions for harvesting operations using UN M49 standards.
    
    Supports hierarchical regions (continents, sub-regions, countries) and
    provides geographic boundaries and country membership for filtering.
    """
    
    # Regional codes based on UN M49 standard
    REGIONAL_CODES = (
        # Continents
        ('EU', 'Europe'),
        ('AS', 'Asia'), 
        ('AF', 'Africa'),
        ('NA', 'North America'),
        ('SA', 'South America'),
        ('OC', 'Oceania'),
        ('AN', 'Antarctica'),
        
        # Sub-regions
        ('WE', 'Western Europe'),
        ('EE', 'Eastern Europe'),
        ('NE', 'Northern Europe'),
        ('SE', 'Southern Europe'),
        ('EA', 'Eastern Asia'),
        ('SA_AS', 'Southern Asia'),
        ('SEA', 'South-Eastern Asia'),
        ('WA', 'Western Asia'),
        ('CA', 'Central Asia'),
        ('NA_AF', 'Northern Africa'),
        ('WA_AF', 'Western Africa'),
        ('MA', 'Middle Africa'),
        ('EA_AF', 'Eastern Africa'),
        ('SA_AF', 'Southern Africa'),
        ('CA_NA', 'Central America'),
        ('SA_NA', 'South America'),
        ('WI', 'Caribbean'),
        ('AN_OC', 'Australia and New Zealand'),
        ('ME', 'Melanesia'),
        ('MI', 'Micronesia'),
        ('PO', 'Polynesia'),
        
        # Special regions
        ('GLOBAL', 'Global'),
        ('ARCTIC', 'Arctic'),
        ('CUSTOM', 'Custom Region'),
    )
    
    REGION_TYPES = (
        ('continent', 'Continent'),
        ('sub_region', 'Sub-region'),
        ('country', 'Country'),
        ('custom', 'Custom'),
        ('global', 'Global'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(
        max_length=10,
        unique=True,
        choices=REGIONAL_CODES,
        help_text="UN M49 or custom regional code"
    )
    name = models.CharField(max_length=100, help_text="Human-readable region name")
    region_type = models.CharField(max_length=20, choices=REGION_TYPES, default='custom')
    
    # Hierarchical relationship
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='subregions',
        help_text="Parent region (e.g., Europe for Western Europe)"
    )
    
    # Geographic boundaries (optional)
    bbox_north = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    bbox_south = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)  
    bbox_east = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    bbox_west = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    
    # Geometry for complex regional boundaries
    geometry = gis_models.MultiPolygonField(null=True, blank=True, srid=4326)
    
    # Country membership (stored as JSON for flexibility)
    country_codes = models.JSONField(
        default=list,
        help_text="List of ISO 3166-1 alpha-3 country codes in this region"
    )
    
    # Configuration
    is_active = models.BooleanField(default=True)
    enable_harvesting = models.BooleanField(
        default=True,
        help_text="Allow harvesting operations for this region"
    )
    
    # Metadata
    description = models.TextField(blank=True, help_text="Region description and notes")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'datasets_harvestregion'
        ordering = ['region_type', 'name']
        indexes = [
            models.Index(fields=['code']),
            models.Index(fields=['region_type', 'is_active']),
            models.Index(fields=['parent', 'is_active']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.code})"
    
    def get_country_count(self):
        """Return the number of countries in this region."""
        return len(self.country_codes) if self.country_codes else 0
    
    def includes_country(self, country_code):
        """Check if a country code is included in this region."""
        if not self.country_codes:
            return False
        return country_code.upper() in [c.upper() for c in self.country_codes]
    
    def get_all_countries(self):
        """Get all country codes including from sub-regions."""
        countries = set(self.country_codes) if self.country_codes else set()
        
        # Add countries from sub-regions
        for subregion in self.subregions.filter(is_active=True):
            countries.update(subregion.get_all_countries())
            
        return sorted(list(countries))
    
    def save(self, *args, **kwargs):
        """Ensure country codes are always uppercase."""
        if self.country_codes:
            self.country_codes = [code.upper() for code in self.country_codes]
        super().save(*args, **kwargs)


class RegionalHarvestLog(models.Model):
    """
    Log entries for regional harvesting operations.
    
    Tracks harvesting operations by region, harvester type, and provides
    detailed logging for monitoring and debugging.
    """
    
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('running', 'Running'), 
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
        ('timeout', 'Timeout'),
    )
    
    OPERATION_TYPES = (
        ('full_harvest', 'Full Harvest'),
        ('incremental_harvest', 'Incremental Harvest'),
        ('metadata_refresh', 'Metadata Refresh'),
        ('validation', 'Validation'),
        ('cleanup', 'Cleanup'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Operation details
    region = models.ForeignKey(
        HarvestRegion,
        on_delete=models.CASCADE,
        related_name='harvest_logs'
    )
    harvester_type = models.CharField(
        max_length=50,
        help_text="Type of harvester (e.g., 'usgs', 'ordnance_survey')"
    )
    operation_type = models.CharField(
        max_length=30,
        choices=OPERATION_TYPES,
        default='full_harvest'
    )
    
    # Status tracking
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Results and metrics
    datasets_discovered = models.PositiveIntegerField(
        default=0,
        help_text="Number of datasets discovered during harvest"
    )
    datasets_updated = models.PositiveIntegerField(
        default=0,
        help_text="Number of datasets updated or created"
    )
    datasets_failed = models.PositiveIntegerField(
        default=0,
        help_text="Number of datasets that failed processing"
    )
    
    # Performance metrics
    duration_seconds = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0.0)],
        help_text="Total operation duration in seconds"
    )
    api_requests_made = models.PositiveIntegerField(
        default=0,
        help_text="Number of API requests made to external services"
    )
    data_processed_mb = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text="Amount of data processed in megabytes"
    )
    
    # Countries processed (for regional operations)
    countries_processed = models.JSONField(
        default=list,
        help_text="List of country codes that were processed"
    )
    
    # Configuration used
    harvest_config = models.JSONField(
        default=dict,
        help_text="Harvester configuration used for this operation"
    )
    
    # Logging and debugging
    log_messages = models.JSONField(
        default=list,
        help_text="Log messages and debug information from the operation"
    )
    error_details = models.TextField(
        blank=True,
        help_text="Detailed error information if the operation failed"
    )
    
    # User context (optional)
    initiated_by = models.CharField(
        max_length=100,
        blank=True,
        help_text="User or system that initiated the harvest"
    )
    
    # Celery task tracking
    task_id = models.CharField(
        max_length=255,
        blank=True,
        help_text="Celery task ID for tracking background execution"
    )
    
    class Meta:
        db_table = 'datasets_regionalharvestlog'
        ordering = ['-started_at']
        indexes = [
            models.Index(fields=['region', 'status']),
            models.Index(fields=['harvester_type', 'started_at']),
            models.Index(fields=['status', 'started_at']),
            models.Index(fields=['operation_type', 'started_at']),
        ]
    
    def __str__(self):
        return f"{self.harvester_type} - {self.region.name} ({self.status})"
    
    def mark_completed(self, datasets_updated=0, datasets_failed=0):
        """Mark the harvest operation as completed."""
        self.status = 'completed'
        self.completed_at = timezone.now()
        self.datasets_updated = datasets_updated
        self.datasets_failed = datasets_failed
        
        if self.started_at and self.completed_at:
            duration = self.completed_at - self.started_at
            self.duration_seconds = duration.total_seconds()
            
        self.save()
    
    def mark_failed(self, error_message):
        """Mark the harvest operation as failed with error details."""
        self.status = 'failed'
        self.completed_at = timezone.now()
        self.error_details = error_message
        
        if self.started_at and self.completed_at:
            duration = self.completed_at - self.started_at
            self.duration_seconds = duration.total_seconds()
            
        self.save()
    
    def add_log_message(self, level, message):
        """Add a log message to the operation log."""
        log_entry = {
            'timestamp': timezone.now().isoformat(),
            'level': level,
            'message': str(message)
        }
        
        if not self.log_messages:
            self.log_messages = []
        self.log_messages.append(log_entry)
        self.save(update_fields=['log_messages'])
    
    def get_duration_display(self):
        """Get human-readable duration string."""
        if not self.duration_seconds:
            return "Unknown"
        
        seconds = int(self.duration_seconds)
        if seconds < 60:
            return f"{seconds}s"
        elif seconds < 3600:
            minutes = seconds // 60
            remaining_seconds = seconds % 60
            return f"{minutes}m {remaining_seconds}s"
        else:
            hours = seconds // 3600
            remaining_minutes = (seconds % 3600) // 60
            return f"{hours}h {remaining_minutes}m"
    
    @property
    def success_rate(self):
        """Calculate success rate as percentage."""
        total = self.datasets_discovered
        if total == 0:
            return 0
        return round((self.datasets_updated / total) * 100, 1)