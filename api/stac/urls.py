from django.urls import path
from . import views

app_name = 'stac'

urlpatterns = [
    # STAC API - Core
    path('', views.STACLandingPageView.as_view(), name='stac_landing_page'),
    path('conformance', views.STACConformanceView.as_view(), name='stac_conformance'),
    path('api', views.STACAPIDefinitionView.as_view(), name='stac_api_definition'),

    # STAC API - Collections
    path('collections', views.STACCollectionsView.as_view(), name='stac_collections'),
    path('collections/<str:collection_id>', views.STACCollectionView.as_view(), name='stac_collection'),

    # STAC API - Items
    path('collections/<str:collection_id>/items', views.STACItemsView.as_view(), name='stac_collection_items'),
    path('collections/<str:collection_id>/items/<str:item_id>', views.STACItemView.as_view(), name='stac_item'),

    # STAC API - Item Search
    path('search', views.STACSearchView.as_view(), name='stac_search'),

    # STAC API - Top-level Items (cross-collection listing)
    path('items', views.STACSearchView.as_view(), name='stac_items'),
]

