from django.urls import path
from . import views

urlpatterns = [
    # OGC API - Common
    path('', views.OGCLandingPageView.as_view(), name='ogc_landing_page'),
    path('api', views.OGCAPIDefinitionView.as_view(), name='ogc_api_definition'),
    path('conformance', views.OGCConformanceView.as_view(), name='ogc_conformance'),
    
    # OGC API - Features
    path('collections', views.OGCCollectionsView.as_view(), name='ogc_collections'),
    path('collections/<str:collection_id>', views.OGCCollectionView.as_view(), name='ogc_collection'),
    path('collections/<str:collection_id>/items', views.OGCCollectionItemsView.as_view(), name='ogc_collection_items'),
    path('collections/<str:collection_id>/items/<str:feature_id>', views.OGCFeatureView.as_view(), name='ogc_feature'),
]