"""
Django settings configuration for Supabase integration.

Add these settings to your Django settings.py file to configure Supabase authentication.
"""

import os
from typing import List

# =============================================================================
# SUPABASE CONFIGURATION
# =============================================================================

# Supabase project URL (required)
SUPABASE_URL = os.getenv('SUPABASE_URL', '')

# Supabase anonymous key (required for frontend)
SUPABASE_ANON_KEY = os.getenv('SUPABASE_ANON_KEY', '')

# Supabase service role key (required for backend operations)
# This key has full access to your database, keep it secure!
SUPABASE_SERVICE_ROLE_KEY = os.getenv('SUPABASE_SERVICE_ROLE_KEY', '')

# JWT secret for token validation (required)
SUPABASE_JWT_SECRET = os.getenv('SUPABASE_JWT_SECRET', '')

# Webhook secret for validating Supabase webhooks (optional)
SUPABASE_WEBHOOK_SECRET = os.getenv('SUPABASE_WEBHOOK_SECRET', '')

# =============================================================================
# AUTHENTICATION CONFIGURATION
# =============================================================================

# Whether to require email confirmation before allowing access (recommended: True)
SUPABASE_REQUIRE_EMAIL_CONFIRMATION = True

# Whether to log successful authentication attempts (for debugging)
SUPABASE_LOG_AUTHENTICATION = False

# =============================================================================
# DJANGO REST FRAMEWORK CONFIGURATION
# =============================================================================

# Update your REST_FRAMEWORK settings to use Supabase authentication
REST_FRAMEWORK_SUPABASE = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'core.auth.supabase_auth.SupabaseJWTAuthentication',
        # Keep Django session auth for admin interface and legacy endpoints
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 50
}

# =============================================================================
# CORS CONFIGURATION (if using django-cors-headers)
# =============================================================================

# Update CORS settings to allow Supabase domains
CORS_ALLOWED_ORIGINS_SUPABASE = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://your-domain.com",
    "https://www.your-domain.com",
]

# Allow credentials for Supabase auth
CORS_ALLOW_CREDENTIALS = True

# =============================================================================
# LOGGING CONFIGURATION
# =============================================================================

LOGGING_SUPABASE = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'file_supabase': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': os.path.join(os.path.dirname(__file__), '..', '..', 'logs', 'supabase.log'),
            'formatter': 'verbose',
        },
        'console_supabase': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
    },
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'loggers': {
        'core.auth.supabase_auth': {
            'handlers': ['file_supabase', 'console_supabase'],
            'level': 'INFO',
            'propagate': False,
        },
        'core.auth.supabase_client': {
            'handlers': ['file_supabase', 'console_supabase'],
            'level': 'INFO',
            'propagate': False,
        },
        'core.auth.supabase_views': {
            'handlers': ['file_supabase', 'console_supabase'],
            'level': 'INFO',
            'propagate': False,
        },
        'core.auth.gdpr_views': {
            'handlers': ['file_supabase', 'console_supabase'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# =============================================================================
# REQUIRED DEPENDENCIES
# =============================================================================

# Add these to your requirements.txt:
SUPABASE_DEPENDENCIES = [
    'supabase>=2.0.0',
    'python-jose[cryptography]>=3.3.0',
]

# =============================================================================
# ENVIRONMENT VARIABLES TEMPLATE
# =============================================================================

ENV_TEMPLATE = """
# Supabase Configuration
# Copy these to your .env file and fill in your values

# Your Supabase project URL
SUPABASE_URL=https://your-project-ref.supabase.co

# Supabase anonymous key (safe to use in frontend)
SUPABASE_ANON_KEY=your-anon-key-here

# Supabase service role key (KEEP SECRET - server only)
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key-here

# JWT secret for token validation
SUPABASE_JWT_SECRET=your-jwt-secret-here

# Optional: Webhook secret for validating Supabase webhooks
SUPABASE_WEBHOOK_SECRET=your-webhook-secret-here
"""

# =============================================================================
# FRONTEND ENVIRONMENT VARIABLES
# =============================================================================

FRONTEND_ENV_TEMPLATE = """
# Frontend Environment Variables
# Add these to your React .env file

# Supabase configuration
REACT_APP_SUPABASE_URL=https://your-project-ref.supabase.co
REACT_APP_SUPABASE_ANON_KEY=your-anon-key-here

# API base URL (update to match your backend)
REACT_APP_API_BASE_URL=http://localhost/api
"""

# =============================================================================
# URL CONFIGURATION
# =============================================================================

# Add this to your main urls.py:
URL_PATTERN_EXAMPLE = """
# In your main urls.py file:

from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    # Add Supabase auth endpoints
    path('api/auth/', include('core.auth.urls')),
    # Your other URL patterns...
]
"""

# =============================================================================
# MIGRATION GUIDE
# =============================================================================

MIGRATION_STEPS = """
# Supabase Integration Migration Steps:

1. Install dependencies:
   pip install supabase python-jose[cryptography]

2. Set up environment variables in .env file

3. Update Django settings.py to include Supabase configuration

4. Run the Supabase schema creation script in your Supabase dashboard

5. Update your main urls.py to include auth endpoints

6. Update REST_FRAMEWORK settings to use SupabaseJWTAuthentication

7. Install frontend dependencies:
   npm install @supabase/supabase-js

8. Replace AuthContext with SupabaseAuthContext in your React app

9. Update API calls to use Supabase JWT tokens

10. Configure Supabase authentication settings in dashboard

11. Set up email templates for verification and password reset

12. Test the complete authentication flow
"""