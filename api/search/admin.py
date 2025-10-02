<<<<<<< HEAD
﻿# Register your models here.
=======
﻿from django.contrib import admin
from django.utils import timezone
from django.contrib.gis.admin import OSMGeoAdmin
from django.http import HttpResponse
import csv
import io

from .models import GeocodingCache


class GeocodingCacheAdmin(OSMGeoAdmin):
    """Admin interface for GeocodingCache model with spatial editing capabilities"""
    
    list_display = [
        'query_text',
        'country_code',
        'provider_name',
        'confidence_score',
        'hit_count',
        'created_at',
        'expires_at'
    ]
    
    list_filter = [
        'provider_name',
        'country_code',
        'created_at',
        'expires_at'
    ]
    
    search_fields = [
        'query_text',
        'display_name'
    ]
    
    readonly_fields = [
        'hit_count',
        'last_accessed',
        'created_at',
        'updated_at'
    ]
    
    ordering = ['-created_at']
    
    fieldsets = (
        ('Query Information', {
            'fields': ('query_text', 'query_lower', 'country_code'),
            'description': 'Original query, lowercase form (for lookups) and optional country restriction.'
        }),
        ('Geographic Fields', {
            'fields': ('coordinates', 'display_name', 'place_type', 'place_class', 'buffer_km'),
            'description': 'Spatial geometry and human readable place information.'
        }),
        ('Metadata & Quality', {
            'fields': ('provider_name', 'confidence_score', 'importance'),
            'description': 'Provider and quality metrics useful for ranking and diagnostics.'
        }),
        ('Cache Management', {
            'fields': ('expires_at', 'hit_count', 'last_accessed'),
            'description': 'Expiration and usage statistics for cache maintenance.'
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    actions = ['clear_expired_cache', 'reset_hit_counts', 'export_cache_stats']
    
    def clear_expired_cache(self, request, queryset):
        """
        Admin action to remove expired entries.
        If a selection is provided, only removes expired entries from that selection.
        If no selection is provided (i.e. action applied to all), removes all expired entries.
        """
        # Determine scope: selected queryset vs all expired entries
        if queryset is not None and queryset.exists():
            target_qs = queryset.filter(expires_at__lt=timezone.now())
        else:
            target_qs = GeocodingCache.objects.filter(expires_at__lt=timezone.now())
        
        expired_count = target_qs.count()
        if expired_count == 0:
            self.message_user(request, "No expired cache entries found to delete.")
            return
        
        # Delete expired entries
        target_qs.delete()
        self.message_user(request, f"Successfully cleared {expired_count} expired cache entries.")
    clear_expired_cache.short_description = "Clear expired cache entries"
    
    def reset_hit_counts(self, request, queryset):
        """
        Admin action to reset hit_count to zero.
        If a selection is provided, resets hit_count only for those entries.
        If no selection is provided, resets hit_count for all entries.
        """
        if queryset is not None and queryset.exists():
            target_qs = queryset
        else:
            target_qs = GeocodingCache.objects.all()
        
        updated_count = target_qs.update(hit_count=0)
        self.message_user(request, f"Reset hit_count to 0 for {updated_count} entries.")
    reset_hit_counts.short_description = "Reset hit counts for selected (or all) entries"
    
    def export_cache_stats(self, request, queryset):
        """
        Admin action to export cache statistics to CSV for analytics.
        Returns an HttpResponse with CSV attachment.
        """
        if queryset is not None and queryset.exists():
            target_qs = queryset
        else:
            target_qs = GeocodingCache.objects.all()
        
        # Prepare CSV in memory
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        
        # Header
        writer.writerow([
            'id',
            'query_text',
            'query_lower',
            'country_code',
            'display_name',
            'provider_name',
            'confidence_score',
            'importance',
            'place_type',
            'place_class',
            'buffer_km',
            'hit_count',
            'last_accessed',
            'created_at',
            'expires_at',
            'is_expired'
        ])
        
        # Write rows
        for obj in target_qs.iterator():
            try:
                coord_x = getattr(obj.coordinates, 'x', '') if obj.coordinates else ''
                coord_y = getattr(obj.coordinates, 'y', '') if obj.coordinates else ''
            except Exception:
                coord_x = coord_y = ''
            
            writer.writerow([
                obj.pk,
                obj.query_text,
                obj.query_lower,
                obj.country_code or '',
                obj.display_name or '',
                obj.provider_name or '',
                f"{obj.confidence_score:.6f}" if obj.confidence_score is not None else '',
                f"{obj.importance:.6f}" if obj.importance is not None else '',
                obj.place_type or '',
                obj.place_class or '',
                f"{obj.buffer_km:.3f}" if obj.buffer_km is not None else '',
                obj.hit_count,
                obj.last_accessed.isoformat() if obj.last_accessed else '',
                obj.created_at.isoformat() if obj.created_at else '',
                obj.expires_at.isoformat() if obj.expires_at else '',
                'YES' if obj.is_expired else 'NO'
            ])
        
        # Build HTTP response
        buffer.seek(0)
        response = HttpResponse(buffer.getvalue(), content_type='text/csv')
        filename = timezone.now().strftime("geocache_export_%Y%m%d_%H%M%S.csv")
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
    export_cache_stats.short_description = "Export cache statistics as CSV"


# Register the admin class with explicit registration
admin.site.register(GeocodingCache, GeocodingCacheAdmin)
>>>>>>> origin/main
