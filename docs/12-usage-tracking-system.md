# Usage Tracking and Rate Limiting System

## Overview

Comprehensive usage tracking and rate limiting system that monitors API usage, enforces subscription limits, and provides detailed analytics for business intelligence and customer management.

## Core Components

### 1. Usage Tracking (`users/utils.py`)

#### UsageTracker Class
Centralized utility for tracking user activity across different actions:

```python
# Track search usage
UsageTracker.track_search(user, "London postcodes", result_count=15, location_type="city")

# Track data exports
UsageTracker.track_export(user, dataset_id=123, export_format="geojson", file_size_bytes=2048)

# Get comprehensive analytics
analytics = UsageTracker.get_user_analytics(user, days=30)
```

**Key Features:**
- **Search Tracking**: Records search queries, result counts, and location types
- **Export Tracking**: Monitors data downloads with format and size tracking
- **Cache Integration**: Uses Redis for daily analytics caching
- **Thread-Safe**: All operations use atomic database updates

#### Analytics Data Structure
```python
{
    'period': {'start_date': '2024-01-01', 'end_date': '2024-01-31', 'days': 30},
    'api_usage': {
        'total_requests': 1250,
        'avg_response_time': 187.5,
        'error_rate': 2.3,
        'most_used_endpoints': [
            {'endpoint': '/api/datasets/search/', 'count': 450},
            {'endpoint': '/api/datasets/export/', 'count': 200}
        ]
    },
    'monthly_totals': {
        'searches': 450,
        'api_calls': 1250,
        'exports': 200
    },
    'subscription': {
        'tier': 'pro',
        'active': True,
        'search_limit': -1,  # -1 = unlimited
        'api_limit': 10000
    }
}
```

### 2. Rate Limiting (`users/utils.py`)

#### RateLimiter Class
Intelligent rate limiting using Redis-based sliding windows:

```python
# Check rate limit
allowed, remaining, reset_time = RateLimiter.check_rate_limit(
    user, 
    action='api_call', 
    window_seconds=3600,  # 1 hour
    max_requests=100
)

# Get rate limit headers for API responses
headers = RateLimiter.get_rate_limit_headers(user, 'search')
```

**Rate Limiting Strategy:**
- **Tier-Based Limits**: Different limits for Free/Pro/Enterprise
- **Action-Specific**: Separate limits for searches, API calls, exports
- **Sliding Windows**: Hourly rate limits prevent burst abuse
- **Graceful Degradation**: Continues on Redis failures

**Rate Limit Calculations:**
```python
# Free Tier: 100 searches/month = ~3 searches/hour
# Pro Tier: Unlimited searches = 999999/hour
# API Calls: Monthly limit / 30 days / 24 hours
hourly_api_limit = monthly_limit // (30 * 24)
```

### 3. Subscription Management (`users/utils.py`)

#### SubscriptionManager Class
Handles subscription status and upgrade recommendations:

```python
# Check subscription status
is_active, message = SubscriptionManager.check_subscription_status(user)

# Get upgrade recommendations based on usage
recommendation = SubscriptionManager.get_upgrade_recommendation(user)

# Calculate overage charges
overage = SubscriptionManager.calculate_overage_charges(user, '2024-01')
```

**Upgrade Recommendation Logic:**
- **Free → Pro**: When search usage ≥ 80% of limit
- **Pro → Enterprise**: When API usage ≥ 80% of limit
- **Benefits Highlighted**: Specific advantages of upgrading

**Overage Pricing:**
- **Free Tier API Calls**: $0.01 per call (normally not allowed)
- **Pro Tier Excess**: $0.001 per API call over limit
- **Enterprise Excess**: $0.0005 per API call over limit

### 4. Enhanced Middleware (`users/middleware.py`)

#### APIUsageTrackingMiddleware
Automatically tracks every API request with comprehensive metadata:

**Tracked Data:**
- Request endpoint and method
- Response status and timing
- Query parameters (sanitized)
- Client IP address and user agent
- User subscription tier and usage percentage

**Response Headers Added:**
```http
X-Response-Time: 187ms
X-Usage-Percentage: 45.2%
X-Subscription-Tier: pro
```

#### RateLimitMiddleware
Enforces intelligent rate limiting before request processing:

**Features:**
- **Anonymous Rate Limiting**: 10 requests/hour for unauthenticated users
- **Subscription Validation**: Checks active status and limits
- **Action Detection**: Automatically categorizes requests (search/export/api)
- **Helpful Errors**: Provides upgrade URLs and retry timing

**HTTP Status Codes:**
- `401 Unauthorized`: Authentication required
- `402 Payment Required`: Subscription expired
- `403 Forbidden`: Insufficient tier
- `429 Too Many Requests`: Rate limit exceeded

#### APIKeyAuthenticationMiddleware
Enables authentication via API keys for programmatic access:

**Supported Headers:**
```http
X-API-Key: gis_abc123def456...
Authorization: Bearer gis_abc123def456...
```

### 5. Decorators (`users/decorators.py`)

#### @require_subscription(allowed_tiers=['pro', 'enterprise'])
Restricts view access to specific subscription tiers:

```python
@require_subscription(['pro', 'enterprise'])
def premium_api_view(request):
    # Only Pro and Enterprise users can access
    pass
```

#### @rate_limit(action='search', max_requests=100, window_seconds=3600)
Applies granular rate limiting to specific views:

```python
@rate_limit(action='search', window_seconds=3600)
def search_datasets(request):
    # Rate limited search endpoint
    pass
```

#### @track_usage(usage_type='export')
Automatically tracks usage for decorated views:

```python
@track_usage('export')
def export_dataset(request, dataset_id):
    # Usage automatically tracked on successful export
    pass
```

#### @require_api_access
Requires Pro or Enterprise subscription for API access:

```python
@require_api_access
def api_only_view(request):
    # Requires has_api_access = True
    pass
```

### 6. Management Commands

#### cleanup_usage_data
Maintains database performance by removing old usage logs:

```bash
# Clean up data older than 90 days (default)
python manage.py cleanup_usage_data

# Keep only 30 days of data
python manage.py cleanup_usage_data --days 30

# Dry run to see what would be deleted
python manage.py cleanup_usage_data --dry-run

# Delete in smaller batches
python manage.py cleanup_usage_data --batch-size 500
```

#### generate_usage_report
Creates comprehensive usage analytics reports:

```bash
# Generate report for current month
python manage.py generate_usage_report

# Generate for specific month
python manage.py generate_usage_report --month 2024-01

# Include detailed per-user breakdown
python manage.py generate_usage_report --include-details

# Custom output file
python manage.py generate_usage_report --output january_report.csv
```

**Report Contents:**
- Summary statistics (total users, activity rates, averages)
- Tier breakdown (usage by subscription level)
- Optional detailed user-by-user analysis
- JSON summary for programmatic access

## Database Schema

### APIUsage Table
```sql
CREATE TABLE users_apiusage (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES auth_user(id),
    endpoint VARCHAR(255),
    request_method VARCHAR(10),
    timestamp TIMESTAMP WITH TIME ZONE,
    response_status INTEGER,
    query_parameters JSONB,
    ip_address INET,
    response_time_ms INTEGER
);

-- Indexes for performance
CREATE INDEX idx_apiusage_user_timestamp ON users_apiusage(user_id, timestamp);
CREATE INDEX idx_apiusage_endpoint_timestamp ON users_apiusage(endpoint, timestamp);
```

### MonthlyUsage Table
```sql
CREATE TABLE users_monthlyusage (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES auth_user(id),
    month DATE,
    search_count INTEGER DEFAULT 0,
    api_call_count INTEGER DEFAULT 0,
    export_count INTEGER DEFAULT 0,
    overage_charges DECIMAL(10,2) DEFAULT 0.00,
    last_updated TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE,
    UNIQUE(user_id, month)
);
```

## Redis Integration

### Cache Keys
```python
# Rate limiting
"rate_limit:{user_id}:{action}:{window_start}"

# Daily analytics  
"search_analytics:{user_id}:{date}"
"export_analytics:{user_id}:{date}"
```

### Cache Configuration
```python
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://redis:6379/1',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        }
    }
}
```

## Performance Considerations

### Database Optimization
- **Batch Operations**: All counter increments use atomic updates
- **Indexes**: Strategic indexing on user_id and timestamp fields
- **Partitioning**: Consider monthly partitioning for APIUsage table at scale
- **Cleanup**: Regular cleanup of old usage data

### Redis Optimization
- **TTL Management**: All cache keys have appropriate expiration
- **Memory Limits**: Daily analytics limited to 100 entries per user
- **Failover**: Graceful degradation when Redis unavailable

### Scalability
- **Async Processing**: Consider Celery for heavy analytics processing
- **Read Replicas**: Use database read replicas for reporting
- **CDN**: Cache public statistics and rate limit responses

## Security Features

### Data Protection
- **IP Logging**: For security monitoring and abuse detection
- **Query Sanitization**: Large parameters truncated before storage
- **Audit Trail**: Complete request/response logging for compliance

### Rate Limiting Security
- **Anonymous Protection**: Strict limits for unauthenticated users
- **Burst Prevention**: Hourly windows prevent sudden usage spikes
- **Tier Enforcement**: Subscription limits strictly enforced

### Privacy Compliance
- **Data Retention**: Configurable cleanup of old usage data
- **Anonymization**: Option to remove personal data while keeping aggregates
- **Export**: Users can request their usage data

## Monitoring and Alerting

### Key Metrics
- **Usage Trends**: Monitor growth in searches, API calls, exports
- **Performance**: Track average response times and error rates
- **Revenue**: Monitor overage charges and upgrade opportunities
- **Security**: Alert on unusual usage patterns or rate limit violations

### Dashboard Integration
- **Real-time Usage**: Current usage vs. limits for each user
- **Trend Analysis**: Usage growth over time by tier
- **Revenue Tracking**: Monthly recurring revenue and overage income
- **Support Insights**: Identify users approaching limits for proactive support

## Integration Examples

### Frontend Dashboard
```javascript
// Get user usage statistics
const response = await fetch('/api/users/usage-stats/', {
    headers: { 'Authorization': `Bearer ${token}` }
});

const usage = await response.json();
console.log(`Search usage: ${usage.usage_percentages.search}%`);
```

### Billing Integration
```python
# Calculate monthly charges for user
def calculate_monthly_bill(user, month):
    profile = user.profile
    usage = profile.get_monthly_usage(month.year, month.month)
    
    base_charge = get_tier_price(profile.subscription_tier)
    overage_charge = SubscriptionManager.calculate_overage_charges(user, month)
    
    return base_charge + overage_charge
```

### API Client Rate Limit Handling
```python
import time
import requests

def api_request_with_retry(url, headers):
    response = requests.get(url, headers=headers)
    
    if response.status_code == 429:  # Rate limited
        retry_after = int(response.headers.get('Retry-After', 60))
        print(f"Rate limited. Retrying after {retry_after} seconds...")
        time.sleep(retry_after)
        return api_request_with_retry(url, headers)
    
    return response
```

## Deployment Notes

### Environment Variables
```bash
# Redis for rate limiting
REDIS_URL=redis://redis:6379/1

# Email for usage alerts
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
USAGE_ALERT_EMAIL=admin@whatswhere.com
```

### Cron Jobs
```bash
# Daily cleanup (run at 2 AM)
0 2 * * * /app/manage.py cleanup_usage_data --days 90

# Monthly reporting (run on 1st of month)
0 3 1 * * /app/manage.py generate_usage_report --include-details
```

### Health Checks
```bash
# Check Redis connectivity
python manage.py shell -c "from django.core.cache import cache; print(cache.get('test', 'Redis OK'))"

# Check usage tracking
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/users/usage-stats/
```