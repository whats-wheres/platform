"""
URL configuration for Supabase authentication views.
"""

from django.urls import path
from . import supabase_views, gdpr_views

app_name = 'supabase_auth'

urlpatterns = [
    # User Profile Management
    path('profile/', supabase_views.UserProfileView.as_view(), name='user_profile'),

    # Subscription Management
    path('subscription/', supabase_views.UserSubscriptionView.as_view(), name='user_subscription'),

    # Usage Statistics
    path('usage/', supabase_views.UserUsageView.as_view(), name='user_usage'),
    path('usage/increment/', supabase_views.increment_usage, name='increment_usage'),
    path('usage/limits/', supabase_views.check_limits, name='check_limits'),

    # Communication Preferences
    path('preferences/', supabase_views.CommunicationPreferencesView.as_view(), name='communication_preferences'),

    # GDPR Compliance
    path('gdpr/export/', gdpr_views.DataExportView.as_view(), name='data_export'),
    path('gdpr/deletion/', gdpr_views.DataDeletionView.as_view(), name='data_deletion'),
    path('gdpr/audit/', gdpr_views.AuditLogView.as_view(), name='audit_log'),
    path('gdpr/summary/', gdpr_views.gdpr_summary, name='gdpr_summary'),

    # Webhooks
    path('webhook/', supabase_views.SupabaseWebhookView.as_view(), name='supabase_webhook'),
]