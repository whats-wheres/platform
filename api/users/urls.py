from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from . import views

app_name = 'users'

urlpatterns = [
<<<<<<< HEAD
    # Authentication endpoints
    path('register/', views.UserRegistrationView.as_view(), name='register'),
    path('login/', views.UserLoginView.as_view(), name='login'),
=======
    # CSRF token
    path('csrf-token/', views.CSRFTokenView.as_view(), name='csrf_token'),
    
    # Authentication endpoints
    path('register/', views.UserRegistrationView.as_view(), name='register'),
    path('login/', views.UserLoginView.as_view(), name='login'),
    path('logout/', views.UserLogoutView.as_view(), name='logout'),
>>>>>>> origin/main
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    
    # Email verification
    path('verify-email/', views.EmailVerificationView.as_view(), name='verify_email'),
    path('resend-verification/', views.resend_verification_email, name='resend_verification'),
    
    # Password reset
    path('password-reset/request/', views.PasswordResetRequestView.as_view(), name='password_reset_request'),
    path('password-reset/', views.PasswordResetView.as_view(), name='password_reset'),
    
    # User profile management
    path('profile/', views.UserProfileView.as_view(), name='profile'),
    path('refresh-api-key/', views.refresh_api_key, name='refresh_api_key'),
<<<<<<< HEAD
=======
    path('theme-preference/', views.update_theme_preference, name='theme_preference'),
>>>>>>> origin/main
    
    # Usage analytics
    path('usage-stats/', views.UserUsageStatsView.as_view(), name='usage_stats'),
    path('api-usage/', views.UserAPIUsageView.as_view(), name='api_usage'),
<<<<<<< HEAD
=======
    
    # TODO: Add new GDPR and MFA endpoints after implementing views
    # # Data export and GDPR
    # path('request-data-export/', views.DataExportRequestView.as_view(), name='request_data_export'),
    # path('data-export/<uuid:request_id>/', views.DataExportDownloadView.as_view(), name='data_export_download'),
    # path('my-data-exports/', views.UserDataExportsView.as_view(), name='my_data_exports'),
    # path('request-account-deletion/', views.AccountDeletionRequestView.as_view(), name='request_account_deletion'),
    # path('consent-management/', views.ConsentManagementView.as_view(), name='consent_management'),
    
    # # Communication preferences
    # path('communication-preferences/', views.CommunicationPreferencesView.as_view(), name='communication_preferences'),
    
    # # MFA endpoints
    # path('mfa/setup/', views.MFASetupView.as_view(), name='mfa_setup'),
    # path('mfa/verify/', views.MFAVerifyView.as_view(), name='mfa_verify'),
    # path('mfa/disable/', views.MFADisableView.as_view(), name='mfa_disable'),
    # path('mfa/backup-codes/', views.MFABackupCodesView.as_view(), name='mfa_backup_codes'),
    
    # # Session management
    # path('sessions/', views.UserSessionsView.as_view(), name='user_sessions'),
    # path('sessions/<int:session_id>/terminate/', views.TerminateSessionView.as_view(), name='terminate_session'),
>>>>>>> origin/main
]