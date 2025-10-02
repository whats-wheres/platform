# Caching Strategy Architecture

## Overview

The GIS Data Platform implements a multi-layered caching strategy designed to improve performance, reduce API load, and provide resilience during service disruptions. This document outlines the caching architecture, implementation details, and best practices.

## Architecture Layers

```
┌─────────────────┐
│   Frontend      │ ← localStorage (Browser Cache)
│   (React)       │
└─────────────────┘
         │
         ▼
┌─────────────────┐
│   API Gateway   │ ← Rate Limiting Cache
│   (Django)      │
└─────────────────┘
         │
         ▼
┌─────────────────┐
│   Redis Cache   │ ← Centralized Cache Layer
│   (In-Memory)   │
└─────────────────┘
         │
         ▼
┌─────────────────┐
│   PostgreSQL    │ ← Persistent Data Layer
│   (Database)    │
└─────────────────┘
```

## Frontend Caching

### Browser localStorage Implementation

#### Dashboard Statistics Cache
- **Purpose**: Provide resilience for critical UI statistics
- **Storage**: Browser localStorage
- **Key**: `dashboard_stats_cache`
- **Duration**: 1 hour (3600000ms)

#### Cache Structure
```javascript
{
  "stats": {
    "total_datasets": 0,
    "data_sources": 0,
    "countries_covered": 0
  },
  "timestamp": 1693486800000
}
```

#### Implementation Details

```javascript
// Cache management class
class StatisticsCache {
  constructor() {
    this.CACHE_KEY = 'dashboard_stats_cache';
    this.CACHE_DURATION = 3600000; // 1 hour
  }

  // Store data with timestamp
  set(data) {
    const cacheData = {
      stats: data,
      timestamp: Date.now()
    };
    localStorage.setItem(this.CACHE_KEY, JSON.stringify(cacheData));
  }

  // Retrieve data with age validation
  get() {
    const cached = localStorage.getItem(this.CACHE_KEY);
    if (!cached) return null;

    const { stats, timestamp } = JSON.parse(cached);
    const age = Date.now() - timestamp;

    return age < this.CACHE_DURATION ? { stats, age } : null;
  }

  // Clear expired or invalid cache
  clear() {
    localStorage.removeItem(this.CACHE_KEY);
  }
}
```

#### Cache Flow Logic

```mermaid
graph TD
    A[Component Mount] --> B{Props Provided?}
    B -->|Yes| C[Use Props Data]
    B -->|No| D[Fetch from API]
    D --> E{API Success?}
    E -->|Yes| F[Cache & Display Data]
    E -->|No| G[Check Cache]
    G --> H{Cache Valid?}
    H -->|Yes| I[Display Cached Data + Timestamp]
    H -->|No| J[Display Zeros]
    C --> F
    F --> K[Show Live Data]
    I --> L[Show Last Updated]
    J --> M[Show Empty State]
```

### Benefits of Frontend Caching

1. **Improved Performance**: Reduces API calls for frequently accessed data
2. **Offline Resilience**: Works during temporary network issues
3. **Reduced Server Load**: Fewer requests to backend systems
4. **Better UX**: Immediate data display with fallback indicators

### Cache Invalidation Strategy

- **Time-based**: Automatic expiration after 1 hour
- **Event-based**: Manual clear on critical updates
- **Version-based**: Clear on application version changes

## Backend Caching (Redis)

### Redis Configuration

```yaml
# docker-compose.yml
redis:
  image: redis:7-alpine
  command: redis-server --appendonly yes --requirepass ${REDIS_PASSWORD}
  networks:
    - backend
```

### Cache Categories

#### 1. Rate Limiting Cache
- **Purpose**: Track API request counts per user/IP
- **TTL**: 1 hour (3600 seconds)
- **Key Pattern**: `rate_limit:{user_id}:{action}:{window}`

```python
# Example key structure
rate_limit:anonymous:anonymous_api:1693486800
rate_limit:user_123:search:1693486800
rate_limit:192.168.1.100:browse:1693486800
```

#### 2. Session Cache
- **Purpose**: User authentication and session management
- **TTL**: 24 hours
- **Key Pattern**: `session:{session_id}`

#### 3. Temporary Data Cache
- **Purpose**: Short-term computation results
- **TTL**: Variable (5 minutes to 1 hour)
- **Key Pattern**: `temp:{operation}:{identifier}`

### Redis Implementation

```python
# Cache utility class
class CacheManager:
    def __init__(self):
        self.redis_client = redis.Redis(
            host=settings.REDIS_HOST,
            password=settings.REDIS_PASSWORD,
            decode_responses=True
        )

    def set_with_ttl(self, key, value, ttl_seconds):
        """Set key with automatic expiration"""
        self.redis_client.setex(
            key, 
            ttl_seconds, 
            json.dumps(value)
        )

    def get_json(self, key):
        """Get and deserialize JSON data"""
        data = self.redis_client.get(key)
        return json.loads(data) if data else None

    def increment_counter(self, key, ttl_seconds):
        """Increment counter with TTL on first set"""
        pipe = self.redis_client.pipeline()
        pipe.incr(key)
        pipe.expire(key, ttl_seconds)
        result = pipe.execute()
        return result[0]  # Return counter value
```

## Caching Best Practices

### 1. Cache Key Design
- **Hierarchical**: Use consistent namespace patterns
- **Descriptive**: Include relevant identifiers
- **Versioned**: Add version info for breaking changes

```python
# Good key examples
"stats:v1:dashboard:platform"
"rate_limit:v1:user:123:api_call:20240830_17"
"session:v1:auth:abc123def456"

# Poor key examples  
"stats"
"user123"
"temp_data"
```

### 2. TTL Strategy
- **Short-lived**: Frequently changing data (5-15 minutes)
- **Medium-lived**: Semi-static data (1 hour)
- **Long-lived**: Rarely changing data (24 hours)

### 3. Cache Warming
```python
# Proactive cache population
def warm_dashboard_cache():
    """Pre-populate critical dashboard data"""
    stats = calculate_platform_statistics()
    cache.set_with_ttl("stats:dashboard", stats, 3600)
```

### 4. Cache Invalidation
```python
# Event-driven invalidation
def invalidate_user_cache(user_id):
    """Clear user-specific cached data"""
    pattern = f"user:{user_id}:*"
    keys = cache.redis_client.keys(pattern)
    if keys:
        cache.redis_client.delete(*keys)
```

## Monitoring and Debugging

### Cache Metrics
- **Hit Ratio**: Percentage of requests served from cache
- **Miss Ratio**: Percentage of cache misses
- **Eviction Rate**: Frequency of cache evictions
- **Memory Usage**: Current cache memory consumption

### Debugging Commands

```bash
# Redis debugging
docker exec -it gis_data_platform-redis-1 redis-cli -a redis_dev_password

# List all keys
KEYS *

# Get cache statistics
INFO memory
INFO stats

# Monitor real-time operations
MONITOR

# Check specific key TTL
TTL dashboard_stats_cache

# Memory usage by key pattern
MEMORY USAGE stats:*
```

### Frontend Cache Debugging

```javascript
// Browser console debugging
const cache = localStorage.getItem('dashboard_stats_cache');
const data = JSON.parse(cache);
console.log('Cache data:', data);
console.log('Cache age:', Date.now() - data.timestamp);
console.log('Cache valid:', (Date.now() - data.timestamp) < 3600000);

// Clear specific cache
localStorage.removeItem('dashboard_stats_cache');

// Monitor cache operations
const originalSetItem = localStorage.setItem;
localStorage.setItem = function(key, value) {
  console.log('Cache SET:', key, value);
  originalSetItem.apply(this, arguments);
};
```

## Performance Characteristics

### Cache Performance Metrics

| Cache Layer | Access Time | Capacity | Persistence | Use Case |
|-------------|-------------|----------|-------------|-----------|
| Browser localStorage | ~1ms | ~5-10MB | Session-based | UI resilience |
| Redis Memory | ~0.1ms | ~256MB-1GB | Volatile | Rate limiting, sessions |
| PostgreSQL | ~10-100ms | ~Unlimited | Persistent | Source of truth |

### Optimization Guidelines

1. **Cache High-Traffic Endpoints**: Statistics, user profiles, popular searches
2. **Avoid Caching Large Objects**: Keep individual cache entries < 1MB
3. **Use Appropriate TTLs**: Balance freshness vs performance
4. **Monitor Cache Hit Rates**: Aim for >80% hit rate on cached endpoints
5. **Implement Circuit Breakers**: Fall back gracefully when cache fails

## Disaster Recovery

### Cache Failure Scenarios

#### Redis Unavailable
- **Impact**: Rate limiting disabled, session loss
- **Fallback**: Allow requests, use database for critical operations
- **Recovery**: Restart Redis, repopulate critical caches

#### Browser Cache Corruption
- **Impact**: Statistics show zeros temporarily
- **Fallback**: Fresh API call, recache on success
- **Recovery**: Automatic cache repopulation

#### Database Connection Issues
- **Impact**: API responses may be stale
- **Fallback**: Serve from cache with staleness indicators
- **Recovery**: Database reconnection, cache invalidation

### Recovery Procedures

```python
# Automated cache recovery
def recover_dashboard_cache():
    """Emergency cache recovery procedure"""
    try:
        # Verify Redis connection
        cache.redis_client.ping()
        
        # Repopulate critical caches
        warm_dashboard_cache()
        warm_user_session_cache()
        
        logger.info("Cache recovery completed successfully")
    except Exception as e:
        logger.error(f"Cache recovery failed: {e}")
        # Implement degraded mode operations
        activate_degraded_mode()
```

## Security Considerations

### Cache Security Best Practices

1. **No Sensitive Data**: Never cache passwords, API keys, PII
2. **User Isolation**: Ensure users cannot access others' cached data
3. **Encryption**: Encrypt sensitive cached data at rest
4. **Access Control**: Restrict cache access to authorized services only

### Implementation Example

```python
# Secure cache implementation
class SecureCache:
    def cache_user_data(self, user_id, data):
        # Remove sensitive fields before caching
        safe_data = self.sanitize_user_data(data)
        
        # Use user-specific cache key
        key = f"user:{user_id}:profile"
        
        # Set appropriate TTL
        self.cache.set_with_ttl(key, safe_data, 1800)  # 30 minutes

    def sanitize_user_data(self, data):
        """Remove sensitive information from cache data"""
        sensitive_fields = ['password', 'api_key', 'payment_info']
        return {k: v for k, v in data.items() if k not in sensitive_fields}
```

## Future Enhancements

### Planned Improvements

1. **Distributed Caching**: Multi-node Redis cluster for high availability
2. **Cache Analytics**: Detailed metrics and performance monitoring
3. **Smart Prefetching**: Predictive cache population based on usage patterns
4. **Edge Caching**: CDN integration for static content
5. **Cache Compression**: Reduce memory usage for large datasets

### Implementation Roadmap

- **Phase 1**: Enhanced monitoring and alerting
- **Phase 2**: Distributed cache implementation  
- **Phase 3**: ML-driven cache optimization
- **Phase 4**: Edge caching and CDN integration