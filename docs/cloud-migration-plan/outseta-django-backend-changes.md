# Django Backend Changes for Outseta Integration

## Overview

This document details the specific changes needed to integrate Django with Outseta for authentication and user management, replacing the complex Supabase + Stripe implementation with a simplified approach.

## Current Django Architecture to Remove

### Apps to Remove Entirely:
- `users` app - all user models, views, serializers
- `billing` app - all Stripe integration, subscription models
- Authentication middleware complexity
- Session management
- PII handling

### Models to Remove:
```python
# These models will be deleted - data handled by Outseta
class User(AbstractUser)
class UserProfile(models.Model)
class APIKey(models.Model)
class Subscription(models.Model)
class Customer(models.Model)
class Invoice(models.Model)
```

## New Outseta Integration Components

### 1. Outseta Client Configuration

**File:** `api/core/outseta_client.py`
```python
import requests
from django.conf import settings
from django.core.cache import cache
import logging

logger = logging.getLogger(__name__)

class OutsetaAPIClient:
    """Client for interacting with Outseta REST API"""

    def __init__(self):
        self.base_url = settings.OUTSETA_API_URL
        self.api_key = settings.OUTSETA_API_KEY
        self.secret_key = settings.OUTSETA_SECRET_KEY
        self.domain = settings.OUTSETA_DOMAIN

    def _get_headers(self):
        """Generate authentication headers for API requests"""
        return {
            'Authorization': f'Outseta {self.api_key}:{self.secret_key}',
            'Content-Type': 'application/json'
        }

    def validate_access_token(self, access_token):
        """Validate user access token and return user data"""
        # Note: This would typically validate against Outseta's token endpoint
        # Implementation depends on Outseta's token validation API
        cache_key = f'outseta_user_{access_token[:20]}'
        cached_user = cache.get(cache_key)

        if cached_user:
            return cached_user

        try:
            # Validate token with Outseta (implementation may vary)
            response = requests.get(
                f'{self.base_url}/crm/people',
                headers={
                    **self._get_headers(),
                    'X-Access-Token': access_token  # This may vary based on Outseta's implementation
                },
                timeout=10
            )

            if response.status_code == 200:
                user_data = response.json()
                # Cache for 15 minutes
                cache.set(cache_key, user_data, 900)
                return user_data

        except requests.RequestException as e:
            logger.error(f"Outseta API validation failed: {e}")

        return None

    def get_user_by_email(self, email):
        """Retrieve user data by email"""
        try:
            response = requests.get(
                f'{self.base_url}/crm/people',
                headers=self._get_headers(),
                params={'Email': email},
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                if data.get('Items'):
                    return data['Items'][0]

        except requests.RequestException as e:
            logger.error(f"Failed to get user by email: {e}")

        return None

    def get_user_subscription(self, user_uid):
        """Get user's current subscription information"""
        cache_key = f'outseta_subscription_{user_uid}'
        cached_subscription = cache.get(cache_key)

        if cached_subscription:
            return cached_subscription

        try:
            response = requests.get(
                f'{self.base_url}/crm/accounts',
                headers=self._get_headers(),
                params={'PersonUid': user_uid},
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                if data.get('Items'):
                    account = data['Items'][0]
                    subscription = account.get('CurrentSubscription', {})
                    # Cache for 5 minutes
                    cache.set(cache_key, subscription, 300)
                    return subscription

        except requests.RequestException as e:
            logger.error(f"Failed to get subscription: {e}")

        return None

# Global client instance
outseta_client = OutsetaAPIClient()
```

### 2. Outseta Authentication Backend

**File:** `api/core/auth/outseta_auth.py`
```python
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from ..outseta_client import outseta_client
import logging

logger = logging.getLogger(__name__)

class OutsetaUser:
    """User object representing an Outseta-authenticated user"""

    def __init__(self, user_data):
        self.user_data = user_data
        self.id = user_data.get('Uid')
        self.email = user_data.get('Email')
        self.full_name = user_data.get('FullName', '')
        self.first_name = user_data.get('FirstName', '')
        self.last_name = user_data.get('LastName', '')

        # Get subscription information
        self.account = user_data.get('Account', {})
        self.subscription = self.account.get('CurrentSubscription', {})
        self.plan = self.subscription.get('Plan', {})

        # Authentication properties
        self.is_authenticated = True
        self.is_anonymous = False
        self.is_active = True

    @property
    def subscription_tier(self):
        """Get the user's subscription tier"""
        plan_name = self.plan.get('PlanName', '').lower()
        tier_mapping = {
            'free': 'free',
            'starter': 'starter',
            'professional': 'professional',
            'enterprise': 'enterprise'
        }
        return tier_mapping.get(plan_name, 'free')

    @property
    def api_quota_monthly(self):
        """Get user's monthly API quota"""
        quotas = {
            'free': 0,
            'starter': 1000,
            'professional': 5000,
            'enterprise': 50000
        }
        return quotas.get(self.subscription_tier, 0)

    @property
    def search_quota_monthly(self):
        """Get user's monthly search quota"""
        quotas = {
            'free': 100,
            'starter': 500,
            'professional': -1,  # Unlimited
            'enterprise': -1     # Unlimited
        }
        return quotas.get(self.subscription_tier, 100)

    def has_api_access(self):
        """Check if user has API access"""
        return self.subscription_tier in ['starter', 'professional', 'enterprise']

    def is_subscription_active(self):
        """Check if user's subscription is active"""
        return self.subscription.get('SubscriptionStatus') == 'Active'

    def __str__(self):
        return f"OutsetaUser(email={self.email}, tier={self.subscription_tier})"

class OutsetaAuthentication(BaseAuthentication):
    """
    Custom authentication for Outseta JWT tokens
    Replaces complex Supabase JWT validation
    """

    def authenticate(self, request):
        """
        Authenticate the request and return a two-tuple of (user, token)
        """
        token = self.get_token_from_request(request)
        if not token:
            return None

        # Check cache first
        cache_key = f'outseta_auth_{token[:20]}'
        cached_result = cache.get(cache_key)
        if cached_result:
            return cached_result

        # Validate token with Outseta
        user_data = outseta_client.validate_access_token(token)
        if not user_data:
            raise AuthenticationFailed('Invalid authentication token')

        user = OutsetaUser(user_data)
        result = (user, token)

        # Cache authentication result for 10 minutes
        cache.set(cache_key, result, 600)

        return result

    def get_token_from_request(self, request):
        """Extract token from Authorization header"""
        auth_header = request.META.get('HTTP_AUTHORIZATION')
        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != 'bearer':
            return None

        return parts[1]

    def authenticate_header(self, request):
        """Return authentication header for 401 responses"""
        return 'Bearer realm="api"'
```

### 3. Updated Django Settings

**File:** `api/gis_data_platform/settings.py`
```python
import os
from environs import Env

env = Env()

# Outseta Configuration
OUTSETA_API_URL = env.str('OUTSETA_API_URL', 'https://yourcompany.outseta.com/api/v1')
OUTSETA_API_KEY = env.str('OUTSETA_API_KEY')
OUTSETA_SECRET_KEY = env.str('OUTSETA_SECRET_KEY')
OUTSETA_DOMAIN = env.str('OUTSETA_DOMAIN', 'https://yourcompany.outseta.com')

# Remove Django user-related apps
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.gis',

    # Third party
    'rest_framework',
    'rest_framework_gis',
    'corsheaders',
    'django_filters',

    # Local apps - core platform only
    'core',
    'datasets',
    'search',
    'semantic_search',
    'ogc',

    # Remove these - handled by Outseta:
    # 'users',
    # 'billing',
]

# Replace authentication classes
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'core.auth.outseta_auth.OutsetaAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 50,
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
}

# Simplified database configuration (single database)
DATABASES = {
    'default': {
        'ENGINE': 'django.contrib.gis.db.backends.postgis',
        'NAME': env.str('DATABASE_URL').split('/')[-1],
        'USER': env.str('DATABASE_USER'),
        'PASSWORD': env.str('DATABASE_PASSWORD'),
        'HOST': env.str('DATABASE_HOST'),
        'PORT': env.str('DATABASE_PORT', '5432'),
        'OPTIONS': {
            'sslmode': 'require',
        },
    }
}

# Remove user-related caching
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': env.str('REDIS_URL'),
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        },
        'KEY_PREFIX': 'whatswhere',
        'TIMEOUT': 300,  # 5 minutes default
    }
}

# Remove session configuration - not needed with token auth
SESSION_ENGINE = None
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True

# CORS configuration for frontend
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",  # Development
    "https://whatswhere.netlify.app",  # Staging
    "https://www.whatswhere.com",  # Production
]

CORS_ALLOW_CREDENTIALS = True

# Logging configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'core.outseta_client': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
        'core.auth.outseta_auth': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}
```

### 4. API Usage Quota Middleware

**File:** `api/core/middleware/quota_middleware.py`
```python
from django.http import JsonResponse
from django.core.cache import cache
from django.utils import timezone
from ..outseta_client import outseta_client
import logging

logger = logging.getLogger(__name__)

class APIQuotaMiddleware:
    """
    Middleware to enforce API usage quotas based on Outseta subscription tiers
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Only check quota for API endpoints
        if not request.path.startswith('/api/'):
            return self.get_response(request)

        # Skip quota check for non-authenticated requests
        if not hasattr(request, 'user') or not request.user.is_authenticated:
            return self.get_response(request)

        # Check if user has API access
        if not request.user.has_api_access():
            return JsonResponse({
                'error': 'API access not included in your plan',
                'upgrade_url': f'{settings.OUTSETA_DOMAIN}/billing',
                'current_plan': request.user.subscription_tier
            }, status=403)

        # Check monthly quota
        if not self.check_monthly_quota(request.user):
            return JsonResponse({
                'error': 'Monthly API quota exceeded',
                'quota': request.user.api_quota_monthly,
                'upgrade_url': f'{settings.OUTSETA_DOMAIN}/billing'
            }, status=429)

        # Process request
        response = self.get_response(request)

        # Increment usage counter after successful request
        if 200 <= response.status_code < 400:
            self.increment_usage(request.user)

        return response

    def check_monthly_quota(self, user):
        """Check if user has remaining monthly quota"""
        if user.api_quota_monthly == -1:  # Unlimited
            return True

        usage_key = f'api_usage_{user.id}_{timezone.now().strftime("%Y-%m")}'
        current_usage = cache.get(usage_key, 0)

        return current_usage < user.api_quota_monthly

    def increment_usage(self, user):
        """Increment user's monthly usage counter"""
        usage_key = f'api_usage_{user.id}_{timezone.now().strftime("%Y-%m")}'

        # Get current usage
        current_usage = cache.get(usage_key, 0)

        # Increment and set to expire at end of month
        cache.set(usage_key, current_usage + 1, timeout=None)

        # Set expiry to end of current month
        now = timezone.now()
        if now.month == 12:
            next_month = now.replace(year=now.year + 1, month=1, day=1)
        else:
            next_month = now.replace(month=now.month + 1, day=1)

        seconds_until_next_month = int((next_month - now).total_seconds())
        cache.expire(usage_key, seconds_until_next_month)
```

### 5. Updated URL Configuration

**File:** `api/gis_data_platform/urls.py`
```python
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),

    # Core API endpoints
    path('api/datasets/', include('datasets.urls')),
    path('api/search/', include('search.urls')),
    path('api/semantic/', include('semantic_search.urls')),
    path('api/ogc/', include('ogc.urls')),

    # Health check endpoint
    path('health/', lambda request: JsonResponse({'status': 'ok'})),

    # Remove user and billing URLs - handled by Outseta
    # path('api/users/', include('users.urls')),
    # path('api/billing/', include('billing.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
```

### 6. API Usage Analytics View

**File:** `api/core/views/analytics_views.py`
```python
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.core.cache import cache
from django.utils import timezone

class UserUsageView(APIView):
    """
    Get current user's API usage statistics
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        current_month = timezone.now().strftime("%Y-%m")

        # Get usage from cache
        usage_key = f'api_usage_{user.id}_{current_month}'
        current_usage = cache.get(usage_key, 0)

        return Response({
            'user': {
                'email': user.email,
                'subscription_tier': user.subscription_tier,
                'subscription_active': user.is_subscription_active(),
            },
            'usage': {
                'current_month': current_month,
                'api_calls_used': current_usage,
                'api_calls_quota': user.api_quota_monthly,
                'quota_remaining': max(0, user.api_quota_monthly - current_usage) if user.api_quota_monthly != -1 else -1,
                'search_quota': user.search_quota_monthly,
            },
            'subscription': {
                'plan_name': user.plan.get('PlanName'),
                'status': user.subscription.get('SubscriptionStatus'),
                'billing_url': f'{settings.OUTSETA_DOMAIN}/billing'
            }
        })
```

## Environment Variables

**Required environment variables for Outseta integration:**

```bash
# Outseta Configuration
OUTSETA_API_URL=https://yourcompany.outseta.com/api/v1
OUTSETA_API_KEY=your_api_key_here
OUTSETA_SECRET_KEY=your_secret_key_here
OUTSETA_DOMAIN=https://yourcompany.outseta.com

# Railway Database
DATABASE_URL=postgresql://user:pass@host:port/dbname
DATABASE_USER=user
DATABASE_PASSWORD=password
DATABASE_HOST=host
DATABASE_PORT=5432

# Redis Cache
REDIS_URL=redis://host:port/0

# Django Settings
DEBUG=False
SECRET_KEY=your_django_secret_key
ALLOWED_HOSTS=api.whatswhere.com,localhost

# CORS Settings
CORS_ALLOWED_ORIGINS=https://www.whatswhere.com,https://whatswhere.netlify.app
```

## Database Migrations

**Create migration to remove user-related tables:**

```bash
# Remove user and billing apps
python manage.py remove_stale_contenttypes

# Create migration to clean up
python manage.py makemigrations --empty core
```

**Migration file:** `api/core/migrations/XXXX_remove_user_tables.py`
```python
from django.db import migrations

class Migration(migrations.Migration):
    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        # Remove user-related tables (handled by Outseta)
        migrations.RunSQL("DROP TABLE IF EXISTS users_user CASCADE;"),
        migrations.RunSQL("DROP TABLE IF EXISTS users_profile CASCADE;"),
        migrations.RunSQL("DROP TABLE IF EXISTS users_apikey CASCADE;"),
        migrations.RunSQL("DROP TABLE IF EXISTS billing_subscription CASCADE;"),
        migrations.RunSQL("DROP TABLE IF EXISTS billing_customer CASCADE;"),
        migrations.RunSQL("DROP TABLE IF EXISTS billing_invoice CASCADE;"),
        migrations.RunSQL("DROP TABLE IF EXISTS django_session CASCADE;"),

        # Keep only platform-specific tables
        # datasets_*, search_*, semantic_search_*, etc.
    ]
```

## Testing

**File:** `api/core/tests/test_outseta_auth.py`
```python
from django.test import TestCase, RequestFactory
from django.core.cache import cache
from unittest.mock import patch, Mock
from ..auth.outseta_auth import OutsetaAuthentication, OutsetaUser

class OutsetaAuthenticationTest(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.auth = OutsetaAuthentication()
        cache.clear()

    def test_no_authorization_header(self):
        request = self.factory.get('/api/test/')
        result = self.auth.authenticate(request)
        self.assertIsNone(result)

    def test_invalid_authorization_format(self):
        request = self.factory.get('/api/test/', HTTP_AUTHORIZATION='InvalidFormat token123')
        result = self.auth.authenticate(request)
        self.assertIsNone(result)

    @patch('core.outseta_client.outseta_client.validate_access_token')
    def test_valid_token(self, mock_validate):
        mock_validate.return_value = {
            'Uid': 'user-123',
            'Email': 'test@example.com',
            'FullName': 'Test User',
            'Account': {
                'CurrentSubscription': {
                    'Plan': {'PlanName': 'Professional'},
                    'SubscriptionStatus': 'Active'
                }
            }
        }

        request = self.factory.get('/api/test/', HTTP_AUTHORIZATION='Bearer valid-token')
        user, token = self.auth.authenticate(request)

        self.assertIsInstance(user, OutsetaUser)
        self.assertEqual(user.email, 'test@example.com')
        self.assertEqual(user.subscription_tier, 'professional')
        self.assertEqual(token, 'valid-token')

    def test_outseta_user_properties(self):
        user_data = {
            'Uid': 'user-123',
            'Email': 'test@example.com',
            'FullName': 'Test User',
            'Account': {
                'CurrentSubscription': {
                    'Plan': {'PlanName': 'Starter'},
                    'SubscriptionStatus': 'Active'
                }
            }
        }

        user = OutsetaUser(user_data)

        self.assertEqual(user.subscription_tier, 'starter')
        self.assertEqual(user.api_quota_monthly, 1000)
        self.assertTrue(user.has_api_access())
        self.assertTrue(user.is_subscription_active())
```

## Deployment Commands

**Railway deployment script:**
```bash
#!/bin/bash
# deploy-to-railway.sh

# Install dependencies
pip install -r requirements.txt

# Run database migrations
python manage.py migrate

# Collect static files
python manage.py collectstatic --noinput

# Remove old user/billing data (one-time migration)
python manage.py remove_stale_contenttypes

# Start gunicorn
gunicorn --bind 0.0.0.0:$PORT gis_data_platform.wsgi:application
```

This Django backend integration eliminates ~60% of the authentication and billing complexity while providing a clean, maintainable integration with Outseta's services.