from django.urls import path
from .os_views import (
    opendata_products,
    opendata_downloads, 
    opendata_area_downloads,
    national_grid_squares,
    health_check
)

urlpatterns = [
    # OS OpenData Downloads (no authentication required)
    path('opendata/products/', opendata_products, name='os_opendata_products'),
    path('opendata/downloads/<str:product_id>/', opendata_downloads, name='os_opendata_downloads'),
    path('opendata/area-downloads/', opendata_area_downloads, name='os_opendata_area_downloads'),
    path('grid-squares/', national_grid_squares, name='os_national_grid_squares'),
    path('health/', health_check, name='os_health_check'),
]