"""
URL configuration for semantic search API
"""
from django.urls import path
from . import views, test_views

app_name = 'semantic_search'

urlpatterns = [
    path('search/', views.SemanticSearchView.as_view(), name='semantic_search'),
    path('test-search/', test_views.SimpleSemanticSearchView.as_view(), name='test_search'),
]