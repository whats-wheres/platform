from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse
from datetime import datetime
<<<<<<< HEAD
=======
from django.conf import settings
from django.conf.urls.static import static
from datasets.views.statistics import DatasetStatisticsView, StatisticsCacheManagementView
>>>>>>> origin/main

def api_health(request):
    return JsonResponse({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'message': 'GIS Data Platform API is running'
    })

<<<<<<< HEAD
def api_statistics(request):
    """Statistics endpoint with real database data"""
    from datasets.models import Dataset
    from core.models import DataSource
    
    total_datasets = Dataset.objects.filter(is_public=True, is_available=True).count()
    
    # Get data sources
    data_sources = list(DataSource.objects.filter(is_active=True).values_list('name', flat=True))
    
    # Get available formats from all datasets
    formats = set()
    datasets = Dataset.objects.filter(is_public=True, is_available=True)
    for dataset in datasets:
        if dataset.formats_available:
            formats.update(dataset.formats_available)
    
    return JsonResponse({
        'total_datasets': total_datasets,
        'data_sources': data_sources,
        'available_formats': list(formats),
        'temporal_range': {'min_date': None, 'max_date': None}
    })

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/datasets/', include('datasets.urls')),
    path('api/datasets/datasets/statistics/', api_statistics, name='api_statistics'),
    path('api/users/', include('users.urls')),
    path('api/billing/', include('billing.urls')),
    path('health/', api_health, name='health'),
    path('', api_health, name='index'),
]
=======
urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/datasets/', include('datasets.urls')),
    # Optimized statistics endpoint with 1-week caching
    path('api/datasets/datasets/statistics/', DatasetStatisticsView.as_view(), name='api_statistics'),
    # Administrative endpoint for cache management
    path('api/datasets/datasets/statistics/cache/', StatisticsCacheManagementView.as_view(), name='api_statistics_cache'),
    path('api/search/', include('search.urls')),
    path('api/users/', include('users.urls')),
    path('api/semantic/', include('semantic_search.urls')),
    path('api/docs/', include('docs.urls')),
    path('api/ogc/', include('ogc.urls')),
    path('api/os/', include('datasets.os_urls')),  # OS Downloads API endpoints
    path('health/', api_health, name='health'),
    path('', api_health, name='index'),
]

# Serve media files during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
>>>>>>> origin/main
