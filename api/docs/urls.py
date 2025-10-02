from django.urls import path
from . import views

urlpatterns = [
    path('', views.APIDocumentationView.as_view(), name='api_documentation'),
    path('fields/', views.FieldReferenceView.as_view(), name='field_reference'),
    path('fields/<str:tier>/', views.FieldReferenceView.as_view(), name='field_reference_tier'),
    path('tiers/', views.TierComparisonView.as_view(), name='tier_comparison'),
    path('autocomplete/', views.AutocompleteDocumentationView.as_view(), name='autocomplete_documentation'),
]