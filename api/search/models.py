<<<<<<< HEAD
﻿# Create your models here.
=======
from django.contrib.gis.db import models
from django.utils import timezone
from django.db.models.signals import pre_save
from django.dispatch import receiver
from core.models import BaseModel
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .geocoding import GeocodeResult


class GeocodingCache(BaseModel):
    """
    Intelligent geocoding result cache with country-aware indexing and TTL support.
    Stores geocoding results from various providers for performance optimization.
    """
    
    query_text = models.CharField(
        max_length=500,
        help_text='Original search query as entered by user'
    )
    query_lower = models.CharField(
        max_length=500,
        db_index=True,
        help_text='Lowercase version of query for case-insensitive matching'
    )
    country_code = models.CharField(
        max_length=3,
        blank=True,
        null=True,
        db_index=True,
        help_text='ISO country code filter used in query (e.g., GB, US, FR)'
    )
    
    # Geographic data
    coordinates = models.PointField(
        srid=4326,
        help_text='Point coordinates in WGS84'
    )
    display_name = models.CharField(
        max_length=500,
        help_text='Formatted address or location name'
    )
    place_type = models.CharField(
        max_length=100,
        help_text='Type of place (city, town, village, etc.)'
    )
    place_class = models.CharField(
        max_length=100,
        help_text='Detailed classification of the place'
    )
    
    # Quality and metadata
    confidence_score = models.FloatField(
        help_text='Quality confidence score from 0.0 to 1.0'
    )
    provider_name = models.CharField(
        max_length=50,
        help_text='Name of geocoding provider that returned this result'
    )
    importance = models.FloatField(
        default=0.5,
        help_text='Importance score for ranking results'
    )
    buffer_km = models.FloatField(
        default=10.0,
        help_text='Suggested search radius in kilometers'
    )
    
    # Cache management
    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When this cache entry expires (null = never expires)'
    )
    external_id = models.CharField(
        max_length=200,
        null=True,
        blank=True,
        db_index=True,
        help_text='External identifier for bbox-aware caching (e.g., bbox:hash)'
    )
    hit_count = models.IntegerField(
        default=0,
        help_text='Number of times this cached result has been accessed'
    )
    last_accessed = models.DateTimeField(
        auto_now=True,
        help_text='Last time this cache entry was accessed'
    )
    
    class Meta:
        db_table = 'search_geocoding_cache'
        indexes = [
            models.Index(fields=['query_lower', 'country_code'], name='geocache_query_country_idx'),
            models.Index(fields=['expires_at'], name='geocache_expires_idx'),
        ]
        # UniqueConstraint removed - using COALESCE-based unique index in migration
        # The migration creates: CREATE UNIQUE INDEX geocache_unique_query_country_coalesce 
        # ON search_geocoding_cache (query_lower, COALESCE(country_code, ''));
        # This handles NULL country_code values properly for uniqueness
        verbose_name = 'Geocoding Cache Entry'
        verbose_name_plural = 'Geocoding Cache Entries'
    
    def __str__(self):
        return f"{self.query_text} ({self.provider_name})"
    
    @property
    def is_expired(self):
        """Check if this cache entry has expired"""
        if self.expires_at is None:
            return False
        return timezone.now() > self.expires_at
    
    def to_geocode_result(self) -> 'GeocodeResult':
        """Convert to service GeocodeResult format"""
        from .geocoding import GeocodeResult
        
        result = GeocodeResult(
            lat=self.coordinates.y,
            lon=self.coordinates.x,
            display_name=self.display_name,
            place_type=self.place_type,
            place_class=self.place_class,
            confidence_score=self.confidence_score,
            provider_name=self.provider_name,
            importance=self.importance,
            buffer_km=self.buffer_km,
            country_code=self.country_code,
            country_name='',  # Not stored in cache, will be populated by service if needed
            admin_hierarchy={},  # Not stored in cache, will be populated by service if needed
            external_id=None,  # Not stored in cache
            from_cache=True  # Mark as from cache for management command tracking
        )
        
        return result


class NegativeGeocodingCache(BaseModel):
    """
    Cache for failed geocoding attempts to avoid repeated API calls.
    Stores queries that consistently fail across all providers.
    """
    
    query_text = models.CharField(
        max_length=500,
        help_text='Original search query that failed geocoding'
    )
    query_lower = models.CharField(
        max_length=500,
        db_index=True,
        help_text='Lowercase version of query for case-insensitive matching'
    )
    country_code = models.CharField(
        max_length=3,
        blank=True,
        null=True,
        db_index=True,
        help_text='ISO country code filter used in failed query (e.g., GB, US, FR)'
    )
    
    # Cache management
    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When this negative cache entry expires (null = never expires)'
    )
    external_id = models.CharField(
        max_length=200,
        null=True,
        blank=True,
        db_index=True,
        help_text='External identifier for bbox-aware negative caching (e.g., bbox:hash)'
    )
    hit_count = models.IntegerField(
        default=0,
        help_text='Number of times this failed query was attempted again'
    )
    last_accessed = models.DateTimeField(
        auto_now=True,
        help_text='Last time someone tried to geocode this failed query'
    )
    
    class Meta:
        db_table = 'search_negative_geocoding_cache'
        indexes = [
            models.Index(fields=['query_lower', 'country_code'], name='neg_geocache_query_country_idx'),
            models.Index(fields=['expires_at'], name='neg_geocache_expires_idx'),
        ]
        verbose_name = 'Negative Geocoding Cache Entry'
        verbose_name_plural = 'Negative Geocoding Cache Entries'
    
    def __str__(self):
        return f"Failed: {self.query_text}"
    
    @property
    def is_expired(self):
        """Check if this negative cache entry has expired"""
        if self.expires_at is None:
            return False
        return timezone.now() > self.expires_at


@receiver(pre_save, sender=GeocodingCache)
def normalize_country_code(sender, instance, **kwargs):
    """Normalize country_code to None for empty/whitespace values to ensure cache consistency"""
    if instance.country_code is not None:
        normalized = instance.country_code.strip() if isinstance(instance.country_code, str) else instance.country_code
        instance.country_code = normalized if normalized else None
>>>>>>> origin/main
