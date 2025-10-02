from django.contrib.gis.db import models
from django.contrib.auth.models import User
from django.core.validators import URLValidator
import uuid

class BaseModel(models.Model):
    """Abstract base model with common fields"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        abstract = True

class DataSource(BaseModel):
    """Model for external data sources"""
    SOURCE_TYPES = [
        ('STAC', 'SpatioTemporal Asset Catalog'),
        ('OGC', 'Open Geospatial Consortium'),
        ('REST', 'REST API'),
        ('WFS', 'Web Feature Service'),
        ('WMS', 'Web Map Service'),
<<<<<<< HEAD
=======
        ('CSW', 'Catalog Service for Web'),
>>>>>>> origin/main
        ('CUSTOM', 'Custom API'),
    ]
    
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    source_type = models.CharField(max_length=10, choices=SOURCE_TYPES)
    base_url = models.URLField(validators=[URLValidator()])
    api_key = models.CharField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)
    last_harvested = models.DateTimeField(null=True, blank=True)
    harvest_frequency = models.DurationField(null=True, blank=True)  # How often to harvest
    
<<<<<<< HEAD
=======
    # STAC-specific metadata for catalog integration
    stac_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="STAC catalog metadata (conformance classes, keywords, providers, etc.)"
    )
    
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'source_type'],
                name='unique_datasource_name_type'
            ),
            models.UniqueConstraint(
                fields=['base_url', 'source_type'],
                name='unique_datasource_url_type'
            )
        ]
        indexes = [
            models.Index(fields=['source_type', 'is_active']),
            models.Index(fields=['last_harvested']),
        ]
    
    def clean(self):
        """Validate DataSource fields and ensure consistency."""
        from django.core.exceptions import ValidationError
        
        # Ensure name is not empty
        if not self.name or not self.name.strip():
            raise ValidationError("DataSource name cannot be empty")
        
        # Validate URL format based on source type
        if self.source_type in ['WFS', 'WMS'] and not self.base_url.lower().endswith(('?', '&')):
            if '?' not in self.base_url:
                self.base_url += '?'
        
        # Ensure unique combination validation
        if self.pk:
            # Check for duplicates during updates
            existing = DataSource.objects.filter(
                models.Q(name=self.name, source_type=self.source_type) |
                models.Q(base_url=self.base_url, source_type=self.source_type)
            ).exclude(pk=self.pk)
            
            if existing.exists():
                raise ValidationError("DataSource with this name/URL and type combination already exists")
    
    def get_user_access_url(self):
        """Get the URL for user access."""
        return self.base_url
    
>>>>>>> origin/main
    def __str__(self):
        return f"{self.name} ({self.source_type})"

class HarvestJob(BaseModel):
    """Model for tracking harvest operations"""
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('RUNNING', 'Running'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
    ]
    
    data_source = models.ForeignKey(DataSource, on_delete=models.CASCADE)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    records_processed = models.IntegerField(default=0)
    records_created = models.IntegerField(default=0)
    records_updated = models.IntegerField(default=0)
    error_message = models.TextField(blank=True)
    
<<<<<<< HEAD
    def __str__(self):
        return f"Harvest {self.data_source.name} - {self.status}"
=======
    # Enhanced fields for Phase 1.3
    batch_size = models.IntegerField(default=1000, help_text='Number of records per batch')
    total_records_found = models.IntegerField(default=0, help_text='Total records discovered')
    current_batch = models.IntegerField(default=0, help_text='Current batch being processed')
    total_batches = models.IntegerField(default=0, help_text='Total batches to process')
    records_skipped = models.IntegerField(default=0, help_text='Records skipped (duplicates, invalid, etc.)')
    records_failed = models.IntegerField(default=0, help_text='Records that failed to process')
    progress_percentage = models.FloatField(default=0.0, help_text='Progress percentage (0-100)')
    processing_rate_per_second = models.FloatField(null=True, blank=True, help_text='Records processed per second')
    estimated_completion = models.DateTimeField(null=True, blank=True, help_text='Estimated completion time')
    memory_usage_mb = models.FloatField(null=True, blank=True, help_text='Peak memory usage in MB')
    harvest_config = models.JSONField(default=dict, blank=True, help_text='Harvester configuration parameters')
    performance_metrics = models.JSONField(default=dict, blank=True, help_text='Performance metrics and timing data')
    
    def __str__(self):
        return f"Harvest {self.data_source.name} - {self.status}"


class HarvestJobLog(models.Model):
    """Detailed logging for harvest operations"""
    LEVEL_CHOICES = [
        ('DEBUG', 'Debug'),
        ('INFO', 'Info'), 
        ('WARNING', 'Warning'),
        ('ERROR', 'Error'),
        ('CRITICAL', 'Critical')
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    harvest_job = models.ForeignKey(HarvestJob, on_delete=models.CASCADE, related_name='logs')
    timestamp = models.DateTimeField(auto_now_add=True)
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES)
    message = models.TextField()
    batch_number = models.IntegerField(null=True, blank=True)
    record_id = models.CharField(max_length=255, blank=True)
    extra_data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'core_harvestjoblog'
        verbose_name = 'Harvest Job Log'
        verbose_name_plural = 'Harvest Job Logs'
        indexes = [
            models.Index(fields=['harvest_job', 'timestamp'], name='log_job_time_idx'),
            models.Index(fields=['level', 'timestamp'], name='log_level_time_idx'),
            models.Index(fields=['batch_number'], name='log_batch_idx'),
        ]


class HarvestMetrics(models.Model):
    """Performance metrics for harvest operations"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    data_source = models.ForeignKey(DataSource, on_delete=models.CASCADE, related_name='metrics')
    date = models.DateField(auto_now_add=True)
    total_records_processed = models.IntegerField(default=0)
    total_records_created = models.IntegerField(default=0)
    total_records_updated = models.IntegerField(default=0)
    total_records_failed = models.IntegerField(default=0)
    average_processing_time_seconds = models.FloatField(default=0.0)
    peak_memory_usage_mb = models.FloatField(default=0.0)
    total_processing_time_seconds = models.FloatField(default=0.0)
    success_rate_percentage = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'core_harvestmetrics'
        verbose_name = 'Harvest Metrics'
        verbose_name_plural = 'Harvest Metrics'
        unique_together = [('data_source', 'date')]
        indexes = [
            models.Index(fields=['data_source', 'date'], name='metrics_source_date_idx'),
            models.Index(fields=['date'], name='metrics_date_idx'),
        ]
>>>>>>> origin/main
