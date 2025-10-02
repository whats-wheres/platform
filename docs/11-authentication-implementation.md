# Authentication System Implementation

## Overview

Complete Django-based authentication system with JWT tokens, email verification, subscription management, and comprehensive usage tracking.

## Core Components

### Models (`users/models.py`)

#### UserProfile Model
Extends Django's User model with subscription and API management:

```python
class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    subscription_tier = models.CharField(choices=SUBSCRIPTION_TIERS, default='free')
    api_key = models.CharField(max_length=64, unique=True, editable=False)
    monthly_search_limit = models.IntegerField(default=100)
    monthly_api_limit = models.IntegerField(default=0)
    email_verified = models.BooleanField(default=False)
```

**Key Methods:**
- `generate_api_key()`: Creates unique API keys with format `gis_{uuid}`
- `set_tier_limits()`: Automatically sets usage limits based on subscription tier
- `has_exceeded_limits()`: Checks if user has exceeded monthly limits
- `get_usage_percentage()`: Returns usage as percentage of limit

#### APIUsage Model
Tracks every API request for analytics and billing:

```python
class APIUsage(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    endpoint = models.CharField(max_length=255)
    request_method = models.CharField(max_length=10)
    timestamp = models.DateTimeField(auto_now_add=True)
    response_status = models.IntegerField()
    query_parameters = models.JSONField(default=dict)
    ip_address = models.GenericIPAddressField()
    response_time_ms = models.IntegerField(default=0)
```

#### MonthlyUsage Model
Aggregates usage data for billing and limit enforcement:

```python
class MonthlyUsage(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    month = models.DateField()  # First day of the month
    search_count = models.IntegerField(default=0)
    api_call_count = models.IntegerField(default=0)
    export_count = models.IntegerField(default=0)
    overage_charges = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
```

**Thread-safe Increment Methods:**
- `increment_search()`: Atomically increments search counter
- `increment_api_call()`: Atomically increments API call counter
- `increment_export()`: Atomically increments export counter

### Authentication Views (`users/views.py`)

#### Registration Flow
1. **UserRegistrationView**: Creates user account (inactive by default)
2. **Email Verification**: Sends verification email with 24-hour token
3. **Account Activation**: Verifies token and activates account

#### Login Flow
1. **UserLoginView**: Validates credentials
2. **JWT Token Generation**: Creates access and refresh tokens
3. **Profile Data**: Returns user profile with subscription info

#### Password Reset Flow
1. **PasswordResetRequestView**: Generates reset token
2. **Email Notification**: Sends reset link
3. **PasswordResetView**: Validates token and updates password

### API Endpoints (`users/urls.py`)

```
POST /api/users/register/          - User registration
POST /api/users/login/             - User login (returns JWT)
POST /api/users/token/refresh/     - Refresh JWT token
POST /api/users/verify-email/      - Email verification
POST /api/users/resend-verification/ - Resend verification email
POST /api/users/password-reset/request/ - Request password reset
POST /api/users/password-reset/    - Reset password with token
GET  /api/users/profile/           - Get user profile
PATCH /api/users/profile/          - Update user profile
POST /api/users/refresh-api-key/   - Generate new API key
GET  /api/users/usage-stats/       - Get usage statistics
GET  /api/users/api-usage/         - Get API usage logs
```

### Middleware (`users/middleware.py`)

#### APIUsageTrackingMiddleware
- Tracks all API requests automatically
- Records response times, status codes, IP addresses
- Updates monthly usage counters
- Skips authentication endpoints to prevent loops

#### RateLimitMiddleware
- Enforces subscription tier limits before processing requests
- Returns HTTP 429 (Too Many Requests) when limits exceeded
- Returns HTTP 402 (Payment Required) for expired subscriptions
- Provides upgrade/renewal URLs in error responses

#### APIKeyAuthenticationMiddleware
- Authenticates users via `X-API-Key` or `Authorization: Bearer` headers
- Works alongside JWT authentication
- Validates user is active and email verified

### Django Signals (`users/signals.py`)

Automatically creates UserProfile when User is created:

```python
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)
```

### Serializers (`users/serializers.py`)

#### UserRegistrationSerializer
- Validates password strength and confirmation
- Ensures unique email addresses
- Creates inactive user requiring email verification

#### UserLoginSerializer
- Validates credentials and account status
- Returns user object for JWT token generation

#### UserProfileSerializer
- Read-only profile data with computed fields
- Includes subscription status and usage percentages

#### MonthlyUsageSerializer
- Usage statistics with percentage calculations
- Formatted month display

### Admin Interface (`users/admin.py`)

Enhanced Django admin with:
- **User Management**: Inline profile editing, subscription overview
- **Bulk Actions**: Email verification, API key regeneration, tier changes
- **Usage Analytics**: API usage logs with CSV export
- **Billing Reports**: Monthly usage with billing data export

## Security Features

### Password Security
- Django's built-in password validation
- Secure password hashing with PBKDF2
- Password reset with time-limited tokens

### API Security
- JWT tokens with configurable expiration
- API key authentication for programmatic access
- Rate limiting based on subscription tiers
- Request logging for audit trails

### Email Verification
- Required for account activation
- Time-limited verification tokens (24 hours)
- Secure token generation using Django's crypto utilities

### Data Protection
- IP address logging for security monitoring
- Query parameter sanitization (truncated if too large)
- Secure API key generation with UUID

## Usage Limits by Tier

### Free Tier ($0/month)
- 100 searches per month
- No API access
- Basic support

### Pro Tier ($29/month)
- Unlimited searches
- 10,000 API calls per month
- Priority support

### Enterprise Tier ($299/month)
- Unlimited searches
- 100,000 API calls per month
- Dedicated support

## Database Schema

### Indexes
- `users_userprofile` - User profile data
- `users_apiusage` - API request logs with indexes on (user, timestamp) and (endpoint, timestamp)
- `users_monthlyusage` - Monthly aggregates with unique constraint on (user, month)

### Relationships
- User (1) ←→ (1) UserProfile
- User (1) ←→ (Many) APIUsage
- User (1) ←→ (Many) MonthlyUsage

## Email Configuration

Requires Django email settings:

```python
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'  # or your SMTP server
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'your-email@gmail.com'
EMAIL_HOST_PASSWORD = 'your-app-password'
DEFAULT_FROM_EMAIL = 'WhatsWhere <noreply@whatswhere.com>'
FRONTEND_URL = 'https://whatswhere.com'  # for email links
```

## JWT Configuration

Requires `djangorestframework-simplejwt` settings:

```python
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
}
```

## Logging

Comprehensive logging for:
- User registration and login events
- API usage tracking failures
- Rate limit violations
- Security events (invalid API keys, failed authentication)

## Testing Requirements

Test coverage should include:
- User registration with email verification
- Login flow with JWT token generation
- Password reset functionality
- Usage tracking and limit enforcement
- API key authentication
- Rate limiting middleware
- Admin interface actions

## Migration Commands

```bash
# Create and apply migrations
python manage.py makemigrations users
python manage.py migrate

# Create superuser for admin access
python manage.py createsuperuser
```

## Integration Points

### Frontend Integration
- JWT token storage and refresh handling
- API key display and regeneration
- Usage statistics dashboard
- Subscription management UI

### Payment Integration (Future)
- Stripe webhook handling for subscription updates
- Automatic tier upgrades/downgrades
- Invoice generation and management

### Analytics Integration
- Usage data export for business intelligence
- Customer behavior analysis
- Revenue tracking and forecasting