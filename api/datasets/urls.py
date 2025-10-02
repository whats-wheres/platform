from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .datasets_views import DatasetViewSet, DatasetCollectionViewSet
<<<<<<< HEAD
=======
from search.search_views import SearchView, AutocompleteView
from .os_views import (
    opendata_products,
    opendata_downloads, 
    opendata_area_downloads,
    national_grid_squares,
    health_check
)
>>>>>>> origin/main

router = DefaultRouter()
router.register(r'datasets', DatasetViewSet)
router.register(r'collections', DatasetCollectionViewSet)

urlpatterns = [
    path('', include(router.urls)),
<<<<<<< HEAD
=======
    path('search/', SearchView.as_view(), name='search'),
    path('search/autocomplete/', AutocompleteView.as_view(), name='autocomplete'),
    # STAC API endpoints
    path('stac/', include('stac.urls'), name='stac_api'),

    # OS OpenData Downloads (no authentication required)
    path('os/opendata/products/', opendata_products, name='os_opendata_products'),
    path('os/opendata/downloads/<str:product_id>/', opendata_downloads, name='os_opendata_downloads'),
    path('os/opendata/area-downloads/', opendata_area_downloads, name='os_opendata_area_downloads'),
    path('os/grid-squares/', national_grid_squares, name='os_national_grid_squares'),
    path('os/health/', health_check, name='os_health_check'),
>>>>>>> origin/main
]
