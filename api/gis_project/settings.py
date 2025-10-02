import os
from pathlib import Path
from datetime import timedelta
import environ

# Initialize environment variables
env = environ.Env(
<<<<<<< HEAD
    DEBUG=(bool, False),
    STRIPE_TEST_MODE=(bool, True)
=======
    DEBUG=(bool, False)
>>>>>>> origin/main
)

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
<<<<<<< HEAD
SECRET_KEY = 'django-insecure-development-key-change-in-production'

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = ['localhost', '127.0.0.1', 'api', '*']
=======
SECRET_KEY = env('DJANGO_SECRET_KEY', default='django-insecure-development-key-change-in-production')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env('DEBUG', default=False)

ALLOWED_HOSTS = env('ALLOWED_HOSTS', default='localhost,127.0.0.1,api,nginx').split(',')
>>>>>>> origin/main

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.gis',
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'django_filters',
    'core',
    'datasets',
    'search',
    'users',
<<<<<<< HEAD
    'billing',
=======
    'semantic_search',
    'docs',
    'ogc',
>>>>>>> origin/main
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'users.middleware.APIKeyAuthenticationMiddleware',
    'users.middleware.APIUsageTrackingMiddleware',
    'users.middleware.RateLimitMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'gis_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'gis_project.wsgi.application'

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.contrib.gis.db.backends.postgis',
<<<<<<< HEAD
        'NAME': 'gis_platform',
        'USER': 'postgres',
        'PASSWORD': 'postgres',
        'HOST': 'db',
        'PORT': '5432',
=======
        'NAME': env('DB_NAME', default='gis_platform'),
        'USER': env('DB_USER', default='postgres'),
        'PASSWORD': env('DB_PASSWORD', default='postgres'),
        'HOST': env('DB_HOST', default='db'),
        'PORT': env('DB_PORT', default='5432'),
>>>>>>> origin/main
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'static')

<<<<<<< HEAD
=======
# Media files (User uploads)
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

>>>>>>> origin/main
# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# REST Framework configuration
REST_FRAMEWORK = {
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PARSER_CLASSES': [
        'rest_framework.parsers.JSONParser',
    ],
    'DEFAULT_AUTHENTICATION_CLASSES': [
<<<<<<< HEAD
        'rest_framework_simplejwt.authentication.JWTAuthentication',
=======
        'users.authentication.CookieJWTAuthentication',
        'users.authentication.SecureAPIKeyAuthentication',
>>>>>>> origin/main
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20
}

# CORS settings
<<<<<<< HEAD
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://frontend:3000",
]

CORS_ALLOW_CREDENTIALS = True

# JWT Configuration
=======
CORS_ALLOWED_ORIGINS = env('CORS_ALLOWED_ORIGINS', default='http://localhost:3000,http://127.0.0.1:3000').split(',')

# Remove wildcard permissions and restrict to specific origins
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOW_CREDENTIALS = True

# Restrict CORS headers and methods
CORS_ALLOWED_HEADERS = [
    'accept',
    'accept-encoding',
    'authorization',
    'content-type',
    'dnt',
    'origin',
    'user-agent',
    'x-csrftoken',
    'x-requested-with',
]

CORS_ALLOWED_METHODS = [
    'DELETE',
    'GET',
    'OPTIONS',
    'PATCH',
    'POST',
    'PUT',
]

# JWT Configuration - Cookie-based authentication
>>>>>>> origin/main
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'VERIFYING_KEY': None,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_HEADER_NAME': 'HTTP_AUTHORIZATION',
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
    'AUTH_TOKEN_CLASSES': ('rest_framework_simplejwt.tokens.AccessToken',),
    'TOKEN_TYPE_CLAIM': 'token_type',
<<<<<<< HEAD
}

# Email Configuration (Development - uses console backend)
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = 'WhatsWhere <noreply@whatswhere.com>'
=======
    # Cookie settings for security
    'ACCESS_TOKEN_COOKIE_NAME': 'access_token',
    'REFRESH_TOKEN_COOKIE_NAME': 'refresh_token',
    'COOKIE_SECURE': not DEBUG,  # HTTPS only in production
    'COOKIE_HTTP_ONLY': True,  # Prevent XSS attacks
    'COOKIE_SAME_SITE': 'Strict',  # CSRF protection
    'COOKIE_MAX_AGE': 7 * 24 * 60 * 60,  # 7 days
}

# CSRF Configuration for cookie-based auth
CSRF_COOKIE_SECURE = not DEBUG  # HTTPS only in production
CSRF_COOKIE_HTTPONLY = False  # Frontend needs to read CSRF token
CSRF_COOKIE_SAMESITE = 'Lax'
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS
CSRF_COOKIE_NAME = 'csrftoken'

# Session Configuration
SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_AGE = 7 * 24 * 60 * 60  # 7 days

# Email Configuration (Development - uses console backend)
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = 'WhatsWhere <noreply@whats-where.com>'
>>>>>>> origin/main
FRONTEND_URL = 'http://localhost:3000'

# Logging Configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': 'django.log',
        },
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'users': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': True,
        },
        'django': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': True,
        },
    },
}

<<<<<<< HEAD
# Stripe Configuration
STRIPE_PUBLISHABLE_KEY = env('STRIPE_PUBLISHABLE_KEY', default='pk_test_...')
STRIPE_SECRET_KEY = env('STRIPE_SECRET_KEY', default='sk_test_...')
STRIPE_WEBHOOK_SECRET = env('STRIPE_WEBHOOK_SECRET', default='whsec_...')
STRIPE_TEST_MODE = env.bool('STRIPE_TEST_MODE', default=True)
=======
>>>>>>> origin/main

# Frontend URL for redirects
FRONTEND_URL = env('FRONTEND_URL', default='http://localhost:3000')

<<<<<<< HEAD
# Celery Configuration for async webhook processing
CELERY_BROKER_URL = env('CELERY_BROKER_URL', default='redis://redis:6379/0')
CELERY_RESULT_BACKEND = env('CELERY_RESULT_BACKEND', default='redis://redis:6379/0')
=======
# Global Geocoding Service Configuration
# =====================================

# Nominatim geocoding provider settings
NOMINATIM_BASE_URL = env('NOMINATIM_BASE_URL', default='https://nominatim.openstreetmap.org')
NOMINATIM_REQUEST_INTERVAL = float(env('NOMINATIM_REQUEST_INTERVAL', default='1.0'))  # Seconds between requests

# OpenCage geocoding provider settings
OPENCAGE_API_KEY = env('OPENCAGE_API_KEY', default=None)
# Note: OPENCAGE_BASE_URL not supported by official OpenCage client
OPENCAGE_REQUEST_INTERVAL = float(env('OPENCAGE_REQUEST_INTERVAL', default='1.0'))  # 1 request/second default (safe for free tier)
OPENCAGE_HEALTH_CHECK_ENABLED = env.bool('OPENCAGE_HEALTH_CHECK_ENABLED', default=False)
OPENCAGE_LANGUAGE = env('OPENCAGE_LANGUAGE', default='en')  # Result language preference
OPENCAGE_MIN_CONFIDENCE = float(env('OPENCAGE_MIN_CONFIDENCE', default='0.8'))  # Provider confidence threshold

# Validate OPENCAGE_LANGUAGE format
if OPENCAGE_LANGUAGE:
    import re
    # Normalize case: en-gb -> en-GB
    if re.match(r'^[a-z]{2}-[a-z]{2}$', OPENCAGE_LANGUAGE):
        parts = OPENCAGE_LANGUAGE.split('-')
        OPENCAGE_LANGUAGE = f"{parts[0].lower()}-{parts[1].upper()}"
    
    if not re.match(r'^[a-z]{2}(-[A-Z]{2})?$', OPENCAGE_LANGUAGE):
        raise ValueError("OPENCAGE_LANGUAGE must be a language code like 'en', 'en-GB', or 'pt-BR'")
# OPENCAGE_REGION_BIAS="min_lng,min_lat,max_lng,max_lat"  e.g. -0.563,51.280,0.278,51.686
OPENCAGE_REGION_BIAS = env('OPENCAGE_REGION_BIAS', default=None)  # Geographic bias (optional)

# Validate OPENCAGE_REGION_BIAS format if set
if OPENCAGE_REGION_BIAS:
    try:
        coords = OPENCAGE_REGION_BIAS.split(',')
        if len(coords) != 4:
            raise ValueError("OPENCAGE_REGION_BIAS must have exactly 4 comma-separated values")
        min_lng, min_lat, max_lng, max_lat = map(float, coords)
        if not (-90 <= min_lat <= 90 and -90 <= max_lat <= 90):
            raise ValueError("OPENCAGE_REGION_BIAS latitude values must be between -90 and 90")
        if not (-180 <= min_lng <= 180 and -180 <= max_lng <= 180):
            raise ValueError("OPENCAGE_REGION_BIAS longitude values must be between -180 and 180")
        if min_lng >= max_lng or min_lat >= max_lat:
            raise ValueError("OPENCAGE_REGION_BIAS min values must be less than max values")
    except (ValueError, TypeError) as e:
        raise ValueError(f"Invalid OPENCAGE_REGION_BIAS format: {e}")

# Provider configuration
GEOCODING_PROVIDERS = env.list('GEOCODING_PROVIDERS', default=['nominatim', 'opencage'])  # Provider order and selection

# Geocoding cache and performance settings
GEOCODING_CACHE_TTL_DAYS = int(env('GEOCODING_CACHE_TTL_DAYS', default='30'))  # Cache expiry in days
GEOCODING_MIN_CONFIDENCE = float(env('GEOCODING_MIN_CONFIDENCE', default='0.7'))  # Minimum confidence threshold (0.0-1.0)
GEOCODING_REQUEST_TIMEOUT = int(env('GEOCODING_REQUEST_TIMEOUT', default='10'))  # Request timeout in seconds
GEOCODING_MAX_RETRIES = int(env('GEOCODING_MAX_RETRIES', default='3'))  # Maximum retry attempts

# Configuration validation
if not (0.0 <= GEOCODING_MIN_CONFIDENCE <= 1.0):
    raise ValueError(f"GEOCODING_MIN_CONFIDENCE must be between 0.0 and 1.0, got {GEOCODING_MIN_CONFIDENCE}")

if GEOCODING_CACHE_TTL_DAYS < 0:
    raise ValueError(f"GEOCODING_CACHE_TTL_DAYS must be positive, got {GEOCODING_CACHE_TTL_DAYS}")

if not NOMINATIM_BASE_URL.startswith(('http://', 'https://')):
    raise ValueError(f"NOMINATIM_BASE_URL must be a valid URL, got {NOMINATIM_BASE_URL}")

# OpenCage configuration validation
if OPENCAGE_REQUEST_INTERVAL <= 0:
    raise ValueError(f"OPENCAGE_REQUEST_INTERVAL must be positive, got {OPENCAGE_REQUEST_INTERVAL}")

if not (0.0 <= OPENCAGE_MIN_CONFIDENCE <= 1.0):
    raise ValueError(f"OPENCAGE_MIN_CONFIDENCE must be between 0.0 and 1.0, got {OPENCAGE_MIN_CONFIDENCE}")

# Warn if OpenCage is in provider list but API key is missing
if 'opencage' in GEOCODING_PROVIDERS and not OPENCAGE_API_KEY:
    import warnings
    warnings.warn("OpenCage provider is enabled but OPENCAGE_API_KEY is not configured")

# Celery Configuration for async webhook processing
REDIS_PASSWORD = env('REDIS_PASSWORD', default='')
REDIS_AUTH = f":{REDIS_PASSWORD}@" if REDIS_PASSWORD else ""
CELERY_BROKER_URL = env('CELERY_BROKER_URL', default=f'redis://{REDIS_AUTH}redis:6379/0')
CELERY_RESULT_BACKEND = env('CELERY_RESULT_BACKEND', default=f'redis://{REDIS_AUTH}redis:6379/0')
>>>>>>> origin/main
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'UTC'
<<<<<<< HEAD
=======

# Cache Configuration
# ===================
# Statistics cache TTL - 1 hour (3,600 seconds)
STATISTICS_CACHE_TTL = 3600

# Redis Cache Backend Configuration
# Use REDIS_URL if available, otherwise fall back to constructed URL
REDIS_URL_ENV = env('REDIS_URL', default=None)
if REDIS_URL_ENV:
    # Parse REDIS_URL and change database to 1 for caching
    cache_redis_url = REDIS_URL_ENV.replace('/0', '/1')  # Change from db=0 to db=1
else:
    cache_redis_url = f'redis://{REDIS_AUTH}redis:6379/1'

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': cache_redis_url,  # Use db=1 for caching (separate from Celery)
        'KEY_PREFIX': 'gis_stats',
        'TIMEOUT': STATISTICS_CACHE_TTL,  # Default TTL: 1 week
    }
}

# Regional Harvesting System
# ===========================
# All harvesting now uses the Regional Harvesting System via harvest_by_region command
# Configuration is database-driven through HarvestRegion models
# No legacy HARVESTER_CONFIGS needed

# Harvester Performance Configuration
# ===================================
# Performance and retry settings for harvester HTTP sessions

HARVESTER_PERFORMANCE = {
    'retry_backoff_factor': float(env('HARVESTER_RETRY_BACKOFF_FACTOR', default='0.5')),
    'max_retries': int(env('HARVESTER_MAX_RETRIES', default='5')),
    'timeout_seconds': int(env('HARVESTER_TIMEOUT_SECONDS', default='30')),
    'status_forcelist': env.list('HARVESTER_STATUS_FORCELIST', default=[429, 500, 502, 503, 504], cast=int),
    'allowed_methods': env.list('HARVESTER_ALLOWED_METHODS', default=['GET', 'HEAD']),
}

# Validate performance configuration
if HARVESTER_PERFORMANCE['max_retries'] < 0:
    raise ValueError("HARVESTER_MAX_RETRIES must be non-negative")

if HARVESTER_PERFORMANCE['timeout_seconds'] <= 0:
    raise ValueError("HARVESTER_TIMEOUT_SECONDS must be positive")
>>>>>>> origin/main
