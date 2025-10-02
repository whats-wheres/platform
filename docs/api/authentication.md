# Authentication System Documentation

## Overview

The WhatsWhere GIS Platform implements a comprehensive authentication system with multiple access methods, secure session management, and role-based permissions.

## Authentication Methods

### 1. JWT Token Authentication (Web Interface)

**Purpose**: Primary authentication for the React frontend application.

**Flow**:
1. User submits credentials to `/api/auth/login/`
2. Server validates credentials and returns JWT access/refresh token pair
3. Frontend stores tokens securely (HttpOnly cookies recommended)
4. Each API request includes `Authorization: Bearer <access_token>` header
5. Server validates token and processes request
6. Access tokens expire after 1 hour, refresh tokens after 7 days

**Implementation**:
```python
# settings.py
from datetime import timedelta

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
}
```

**Security Features**:
- Automatic token rotation on refresh
- Token blacklisting for logout
- Configurable expiration times
- Secure token storage recommendations

### 2. API Key Authentication (Programmatic Access)

**Purpose**: Authentication for API consumers and third-party integrations.

**Features**:
- Multiple keys per user
- Named keys for organization
- Individual key deactivation
- Usage tracking per key
- Rate limiting based on subscription tier

**Generation**:
```python
def generate_api_key(user, name=None):
    """Generate a new API key for a user"""
    key = secrets.token_urlsafe(32)  # 256-bit entropy
    key_hash = hashlib.sha256(key.encode()).hexdigest()
    
    api_key = APIKey.objects.create(
        user=user,
        key_hash=key_hash,
        name=name or f"API Key {timezone.now().strftime('%Y-%m-%d')}"
    )
    
    return key  # Return plaintext key only once
```

**Usage**:
```bash
curl -H "Authorization: Bearer YOUR_API_KEY" \
  http://localhost:8000/api/datasets/search/?q=elevation
```

### 3. Session Authentication (Admin Interface)

**Purpose**: Django admin interface and internal tools.

**Configuration**:
```python
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'default'
SESSION_COOKIE_AGE = 86400  # 24 hours
SESSION_COOKIE_SECURE = True  # HTTPS only
SESSION_COOKIE_HTTPONLY = True  # No JavaScript access
SESSION_COOKIE_SAMESITE = 'Lax'
```

## User Registration and Verification

### Registration Flow

1. **User Registration**:
   ```python
   POST /api/auth/register/
   {
     "email": "user@example.com",
     "password": "secure_password",
     "first_name": "John",
     "last_name": "Doe",
     "organization": "GIS Company",
     "use_case": "Environmental monitoring"
   }
   ```

2. **Email Verification**:
   - Verification email sent with unique token
   - Token expires after 24 hours
   - Account activated upon email verification

3. **Profile Completion**:
   - Additional profile information can be added
   - Subscription tier selection
   - Terms of service acceptance

### Password Security

- **Hashing**: Django's PBKDF2 with SHA256 (260,000 iterations)
- **Validation**: Minimum 8 characters, complexity requirements
- **Reset**: Secure password reset via email with time-limited tokens

```python
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 8}
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]
```

## Rate Limiting and Throttling

### Subscription-Based Rate Limits

| Tier | Requests/Day | Requests/Minute | Burst Limit |
|------|--------------|-----------------|-------------|
| Free | 1,000 | 10 | 20 |
| Starter | 10,000 | 30 | 60 |
| Professional | 100,000 | 60 | 120 |
| Enterprise | Unlimited | 120 | 240 |

### Implementation

```python
class SubscriptionThrottle(BaseThrottle):
    """Custom throttle based on user subscription tier"""
    
    def allow_request(self, request, view):
        if not request.user.is_authenticated:
            return self.throttle_anon(request)
        
        subscription = getattr(request.user, 'subscription', None)
        tier = subscription.tier if subscription else 'free'
        
        rate_limit = self.get_rate_limit(tier)
        return self.check_rate_limit(request.user, rate_limit)
    
    def get_rate_limit(self, tier):
        rates = {
            'free': (1000, 86400),      # 1000/day
            'starter': (10000, 86400),   # 10000/day
            'professional': (100000, 86400),  # 100000/day
            'enterprise': (None, None)    # Unlimited
        }
        return rates.get(tier, rates['free'])
```

### Rate Limit Headers

All API responses include rate limit information:
```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 999
X-RateLimit-Reset: 1640995200
X-RateLimit-Type: subscription
```

## User Permissions and Roles

### Role Hierarchy

1. **Anonymous Users**: Read-only access to public datasets
2. **Registered Users**: Full search capabilities, limited downloads
3. **Paid Subscribers**: Enhanced features, higher rate limits
4. **Staff Users**: Admin access, user management
5. **Superusers**: Full system access

### Permission Classes

```python
class HasValidSubscription(BasePermission):
    """Check if user has active subscription for premium features"""
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
            
        if view.action in ['list', 'retrieve']:
            return True  # Basic access
            
        subscription = getattr(request.user, 'subscription', None)
        return subscription and subscription.is_active

class APIKeyPermission(BasePermission):
    """Validate API key and check permissions"""
    
    def has_permission(self, request, view):
        api_key = getattr(request.auth, 'key', None)
        if not api_key:
            return False
            
        return api_key.is_active and api_key.user.is_active
```

## Security Best Practices

### Token Security

1. **Storage**: Never store tokens in localStorage; use HttpOnly cookies
2. **Transmission**: Always use HTTPS in production
3. **Rotation**: Implement automatic token rotation
4. **Expiration**: Use short-lived access tokens with refresh mechanism

### API Key Security

1. **Generation**: Use cryptographically secure random generation
2. **Storage**: Store only hashed versions in database
3. **Scope**: Implement key-specific permissions (future enhancement)
4. **Monitoring**: Log all API key usage for audit trails

### General Security

```python
# Security middleware configuration
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'users.middleware.UsageTrackingMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# Security settings
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_HSTS_SECONDS = 31536000  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
X_FRAME_OPTIONS = 'DENY'
```

## Usage Tracking and Analytics

### Tracking Implementation

```python
class UsageTrackingMiddleware:
    """Track API usage for analytics and billing"""
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        start_time = time.time()
        response = self.get_response(request)
        
        if request.path.startswith('/api/'):
            self.record_usage(request, response, start_time)
        
        return response
    
    def record_usage(self, request, response, start_time):
        """Record API usage metrics"""
        usage_data = {
            'user': getattr(request, 'user', None),
            'api_key': getattr(request, 'auth', None),
            'endpoint': request.path,
            'method': request.method,
            'status_code': response.status_code,
            'response_time': time.time() - start_time,
            'timestamp': timezone.now()
        }
        
        # Async task to record usage
        record_usage_task.delay(usage_data)
```

### Analytics Dashboard

Users can view their usage statistics:
- Requests per day/month
- Popular endpoints
- Response time metrics
- Rate limit status
- Billing usage

## Error Handling and Logging

### Authentication Errors

```python
# Standard error responses
{
    "detail": "Authentication credentials were not provided.",
    "code": "authentication_required"
}

{
    "detail": "Invalid token.",
    "code": "token_not_valid"
}

{
    "detail": "API key has been revoked.",
    "code": "api_key_inactive"
}
```

### Security Logging

```python
import logging

security_logger = logging.getLogger('security')

# Log authentication events
def log_authentication_event(user, event_type, ip_address, user_agent):
    security_logger.info(
        f"Authentication event: {event_type}",
        extra={
            'user_id': user.id if user else None,
            'event_type': event_type,
            'ip_address': ip_address,
            'user_agent': user_agent,
            'timestamp': timezone.now()
        }
    )
```

## Testing Authentication

### Unit Tests

```python
class AuthenticationTestCase(TestCase):
    def test_jwt_authentication(self):
        """Test JWT token authentication"""
        user = User.objects.create_user(
            email='test@example.com',
            password='testpass123'
        )
        
        # Test login
        response = self.client.post('/api/auth/login/', {
            'email': 'test@example.com',
            'password': 'testpass123'
        })
        
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        
        # Test protected endpoint
        token = response.data['access']
        response = self.client.get('/api/datasets/search/', 
            HTTP_AUTHORIZATION=f'Bearer {token}'
        )
        self.assertEqual(response.status_code, 200)
    
    def test_api_key_authentication(self):
        """Test API key authentication"""
        user = User.objects.create_user(
            email='test@example.com',
            password='testpass123'
        )
        
        api_key = APIKey.objects.create(
            user=user,
            key_hash=hashlib.sha256(b'test_key').hexdigest()
        )
        
        response = self.client.get('/api/datasets/search/',
            HTTP_AUTHORIZATION='Bearer test_key'
        )
        self.assertEqual(response.status_code, 200)
```

## Migration and Deployment

### Database Migrations

```python
# Create user profile migration
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ('users', '0001_initial'),
    ]
    
    operations = [
        migrations.CreateModel(
            name='UserProfile',
            fields=[
                ('id', models.BigAutoField(primary_key=True)),
                ('user', models.OneToOneField('auth.User', on_delete=models.CASCADE)),
                ('organization', models.CharField(max_length=200, blank=True)),
                ('use_case', models.TextField(blank=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
        ),
    ]
```

### Environment Configuration

```bash
# Authentication settings
JWT_SECRET_KEY=your-jwt-secret-key
JWT_ACCESS_TOKEN_LIFETIME=3600  # 1 hour
JWT_REFRESH_TOKEN_LIFETIME=604800  # 7 days

# Email settings for verification
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
```

This authentication system provides a robust, secure foundation for the GIS platform with multiple access methods, comprehensive security features, and detailed usage tracking.