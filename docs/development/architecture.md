# System Architecture Documentation

## Overview

The WhatsWhere GIS Platform is a comprehensive geospatial data discovery system built with a microservices architecture using Docker containers. The platform aggregates metadata from multiple GIS data sources and provides intelligent search capabilities through both web interface and REST API.

## Table of Contents

- [High-Level Architecture](#high-level-architecture)
- [Component Overview](#component-overview)
- [Data Flow](#data-flow)
- [Database Schema](#database-schema)
- [API Architecture](#api-architecture)
- [Frontend Architecture](#frontend-architecture)
- [Search Architecture](#search-architecture)
- [Security Architecture](#security-architecture)
- [Infrastructure Architecture](#infrastructure-architecture)
- [Scalability Considerations](#scalability-considerations)

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Load Balancer / CDN                      │
│                         (Nginx - Port 80/443)                   │
└─────────────────────┬───────────────────────────────────────────┘
                      │
         ┌────────────┴──────────────┐
         │                           │
┌────────▼─────────┐       ┌────────▼─────────┐
│   Frontend       │       │   API Gateway    │
│   (React SPA)    │       │   (Django REST)  │
│   Port: 3000     │       │   Port: 8000     │
└────────┬─────────┘       └────────┬─────────┘
         │                          │
         │         ┌────────────────┴────────────────┐
         │         │                                 │
         │ ┌───────▼────────┐              ┌────────▼────────┐
         │ │   Background   │              │   Data Sources  │
         │ │   Workers      │              │   Harvesters    │
         │ │   (Celery)     │              │   (Scheduled)   │
         │ └───────┬────────┘              └─────────────────┘
         │         │
    ┌────▼─────────▼──────────────────────────────────────────────┐
    │                 Data Layer                                  │
    │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
    │  │ PostgreSQL  │  │    Redis    │  │  External APIs      │ │
    │  │ + PostGIS   │  │   Cache     │  │  (NASA, USGS, etc)  │ │
    │  │ + pgvector  │  │   Queue     │  │                     │ │
    │  └─────────────┘  └─────────────┘  └─────────────────────┘ │
    └─────────────────────────────────────────────────────────────┘
```

### Container Network Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Docker Host System                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Frontend Network (Bridge)                    │  │
│  │                                                          │  │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐              │  │
│  │  │  Nginx   │──│ Frontend │──│   API    │              │  │
│  │  │ (Proxy)  │  │  (React) │  │ (Django) │              │  │
│  │  └──────────┘  └──────────┘  └────┬─────┘              │  │
│  │                                    │                    │  │
│  └────────────────────────────────────┼────────────────────┘  │
│                                       │                        │
│  ┌────────────────────────────────────┼────────────────────┐  │
│  │          Backend Network (Internal)│                    │  │
│  │                                    │                    │  │
│  │           ┌────────────────────────┴───────┐             │  │
│  │           │                               │             │  │
│  │  ┌────────▼───────┐              ┌─────────▼────┐        │  │
│  │  │  PostgreSQL  │              │     Redis    │        │  │
│  │  │   + PostGIS  │              │    (Cache)   │        │  │
│  │  │   Internal   │              │   Internal   │        │  │
│  │  └──────────────┘              └───────────────┘        │  │
│  │                                                          │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## Component Overview

### Frontend Layer

**Technology**: React 18 with TypeScript
**Port**: 3000
**Responsibilities**:
- User interface for dataset search and discovery
- Interactive map visualization with Leaflet
- User authentication and account management
- Payment integration with Stripe
- Responsive design for mobile and desktop

**Key Components**:
- `SearchBar`: Smart search with autocomplete and thematic presets
- `SearchResults`: Results display with filtering and pagination
- `InteractiveMapView`: Map visualization with dataset footprints
- `FilterPanel`: Advanced filtering interface
- `Dashboard`: User account and API key management

### API Gateway Layer

**Technology**: Django 4.2 + Django REST Framework
**Port**: 8000
**Responsibilities**:
- RESTful API for all client interactions
- Authentication and authorization
- Rate limiting and throttling
- Request validation and response formatting
- API documentation and versioning

**Key Modules**:
- `datasets`: Core dataset management and search
- `users`: User authentication and profiles (consolidated into platform database)
- `billing`: Stripe integration and subscription management
- `semantic_search`: AI-powered search capabilities
- `search`: Traditional text and spatial search with geocoding
- `ogc`: OGC API-Features compliant endpoints
- `docs`: API documentation and schema endpoints
- `core`: Shared utilities and base models

### Background Processing Layer

**Technology**: Celery with Redis broker
**Responsibilities**:
- Data harvesting from external sources
- Batch processing and data enrichment
- Email notifications and reporting
- Scheduled maintenance tasks
- Semantic vector generation

**Key Tasks**:
- `harvest_datasets`: Fetch data from external APIs
- `update_embeddings`: Generate semantic search vectors
- `cleanup_old_data`: Maintenance and cleanup tasks
- `send_notifications`: User and admin notifications

### Data Layer

#### Primary Database: PostgreSQL + PostGIS + pgvector

**Technology**: PostgreSQL 15 with PostGIS 3.4 and pgvector 0.5.1
**Responsibilities**:
- Primary data storage for all application data
- Spatial data operations and indexing
- Vector similarity search for semantic queries
- Full-text search capabilities

**Key Extensions**:
- **PostGIS**: Spatial data types and operations
- **pgvector**: Vector similarity search for AI embeddings
- **pg_trgm**: Trigram-based text search
- **uuid-ossp**: UUID generation

#### Cache Layer: Redis

**Technology**: Redis 7
**Responsibilities**:
- API response caching (TTL: 5 minutes)
- Session storage
- Celery task queue and results
- Rate limiting counters
- Temporary data storage

**Cache Strategies**:
- Search results: 5-minute TTL
- Dataset metadata: 1-hour TTL
- User sessions: 24-hour TTL
- API rate limits: Rolling window

### External Integrations

#### Data Sources
- **NASA Earthdata**: Satellite imagery and climate data
- **USGS**: Geological and topographic data
- **Ordnance Survey**: UK mapping data
- **OpenStreetMap**: Vector mapping data
- **Environment Agency**: Environmental datasets

#### AI Services
- **Anthropic Claude**: Natural language processing
- **OpenAI**: Embeddings and completions
- **VoyageAI**: Specialized geospatial embeddings

#### Business Services
- **Stripe**: Payment processing and subscription management
- **Email Provider**: SMTP for notifications (Gmail/SendGrid)

## Data Flow

### Search Request Flow

```
1. User Input → SearchBar Component
2. Query Processing → API Request Formation
3. API Gateway → Authentication & Rate Limiting
4. Search Engine → Text/Spatial/Semantic Processing
5. Database Query → PostGIS Spatial Operations
6. Response Formation → JSON Serialization
7. Cache Storage → Redis Cache (5min TTL)
8. Frontend Display → Results Rendering
```

### Data Harvesting Flow

```
1. Scheduled Task → Celery Beat Trigger
2. Harvester Selection → Based on Source Type
3. External API Call → Fetch Metadata
4. Data Validation → Schema Compliance Check
5. Enrichment Process → AI Analysis & Tagging
6. Database Storage → PostgreSQL Insert/Update
7. Vector Generation → Semantic Embeddings
8. Index Update → Spatial & Text Indexes
9. Notification → Admin Alert (if needed)
```

## Database Schema

### Core Entities

#### Dataset Model

```sql
CREATE TABLE datasets_dataset (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(500) NOT NULL,
    description TEXT,
    abstract TEXT,
    data_type VARCHAR(20) NOT NULL, -- 'raster', 'vector', 'timeseries', '3d', 'tabular'
    formats_available JSONB,
    bbox GEOMETRY(POLYGON, 4326),
    geojson_footprint JSONB,
    source VARCHAR(200) NOT NULL,
    source_url TEXT,
    licensing VARCHAR(50) NOT NULL, -- 'open', 'commercial', 'restricted'
    quality_score INTEGER CHECK (quality_score >= 0 AND quality_score <= 100),
    temporal_coverage JSONB,
    spatial_resolution VARCHAR(100),
    coordinate_system VARCHAR(20),
    file_size_mb DECIMAL(10,2),
    has_api BOOLEAN DEFAULT FALSE,
    has_download BOOLEAN DEFAULT FALSE,
    tags TEXT[],
    metadata_url TEXT,
    preview_url TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_updated TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    search_vector tsvector, -- Full-text search
    embedding vector(1536) -- Semantic search embeddings
);

-- Indexes for performance
CREATE INDEX idx_datasets_data_type ON datasets_dataset(data_type);
CREATE INDEX idx_datasets_source ON datasets_dataset(source);
CREATE INDEX idx_datasets_licensing ON datasets_dataset(licensing);
CREATE INDEX idx_datasets_quality ON datasets_dataset(quality_score);
CREATE INDEX idx_datasets_bbox_gist ON datasets_dataset USING GIST(bbox);
CREATE INDEX idx_datasets_search_gin ON datasets_dataset USING GIN(search_vector);
CREATE INDEX idx_datasets_embedding_cosine ON datasets_dataset USING ivfflat (embedding vector_cosine_ops);
```

#### User Model

```sql
CREATE TABLE users_user (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(50),
    last_name VARCHAR(50),
    is_active BOOLEAN DEFAULT TRUE,
    is_staff BOOLEAN DEFAULT FALSE,
    date_joined TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_login TIMESTAMP WITH TIME ZONE,
    email_verified BOOLEAN DEFAULT FALSE,
    organisation VARCHAR(200),
    use_case TEXT
);
```

#### API Key Model

```sql
CREATE TABLE users_apikey (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users_user(id) ON DELETE CASCADE,
    key_hash VARCHAR(255) NOT NULL,
    name VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_used TIMESTAMP WITH TIME ZONE,
    is_active BOOLEAN DEFAULT TRUE,
    rate_limit_tier VARCHAR(20) DEFAULT 'free' -- 'free', 'starter', 'professional', 'enterprise'
);
```

#### Subscription Model

```sql
CREATE TABLE billing_subscription (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users_user(id) ON DELETE CASCADE,
    stripe_subscription_id VARCHAR(100) UNIQUE,
    tier VARCHAR(20) NOT NULL, -- 'free', 'starter', 'professional', 'enterprise'
    status VARCHAR(20) NOT NULL, -- 'active', 'canceled', 'past_due', 'unpaid'
    current_period_start TIMESTAMP WITH TIME ZONE,
    current_period_end TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

### Relationships

```
User (1) ←→ (N) APIKey
User (1) ←→ (1) Subscription
User (1) ←→ (N) UsageRecord
Dataset (N) ←→ (N) SearchQuery (implicit through logs)
```

## API Architecture

### RESTful Design Principles

The API follows REST architectural constraints:

- **Stateless**: Each request contains all necessary information
- **Cacheable**: Responses include caching directives
- **Uniform Interface**: Consistent resource identification and manipulation
- **Layered System**: Client unaware of intermediary layers

### Endpoint Structure

```
/api/v1/
├── datasets/
│   ├── search/              # GET - Search datasets
│   ├── {id}/               # GET - Get specific dataset
│   ├── stats/              # GET - Platform statistics
│   └── facets/             # GET - Available filter options
├── auth/
│   ├── register/           # POST - User registration
│   ├── login/              # POST - User authentication
│   ├── logout/             # POST - User logout
│   ├── refresh/            # POST - Token refresh
│   └── reset-password/     # POST - Password reset
├── users/
│   ├── profile/            # GET, PUT - User profile
│   ├── api-keys/           # GET, POST - API key management
│   └── usage/              # GET - Usage statistics
└── billing/
    ├── subscription/       # GET, POST, PUT - Subscription management
    ├── invoices/           # GET - Invoice history
    └── usage/              # GET - Billing usage data
```

### Authentication & Authorization

```python
# JWT Token-based authentication
AUTHENTICATION_CLASSES = [
    'rest_framework_simplejwt.authentication.JWTAuthentication',
    'users.authentication.APIKeyAuthentication',
]

# Permission hierarchy
PERMISSION_CLASSES = [
    'rest_framework.permissions.IsAuthenticated',
    'users.permissions.HasValidSubscription',
    'users.permissions.RateLimitPermission',
]
```

### Rate Limiting Strategy

```python
# Throttling based on subscription tier
THROTTLE_CLASSES = {
    'anon': '100/hour',
    'free': '1000/day',
    'starter': '10000/day', 
    'professional': '100000/day',
    'enterprise': 'unlimited'
}

# Sliding window implementation with Redis
class SlidingWindowThrottle:
    def get_rate_limit(self, user):
        subscription = user.subscription
        return RATE_LIMITS[subscription.tier]
```

## Frontend Architecture

### Component Hierarchy

```
App
├── Router
│   ├── HomePage
│   │   ├── SearchBar
│   │   └── FeaturedDatasets
│   ├── SearchPage
│   │   ├── SearchBar
│   │   ├── FilterPanel
│   │   ├── SearchResults
│   │   └── InteractiveMapView
│   ├── DatasetDetailPage
│   │   ├── DatasetMetadata
│   │   ├── DatasetPreview
│   │   └── DownloadOptions
│   ├── DashboardPage
│   │   ├── UserProfile
│   │   ├── APIKeyManagement
│   │   ├── UsageStatistics
│   │   └── BillingInfo
│   └── AuthPages
│       ├── Login
│       ├── Register
│       └── PasswordReset
└── Providers
    ├── AuthProvider
    ├── ThemeProvider
    └── ToastProvider
```

### State Management

```javascript
// Context-based state management
const AppContext = {
  auth: {
    user: User | null,
    token: string | null,
    isAuthenticated: boolean
  },
  search: {
    query: string,
    filters: FilterState,
    results: Dataset[],
    totalCount: number,
    loading: boolean
  },
  map: {
    center: [lat, lon],
    zoom: number,
    bounds: BoundingBox,
    searchLocation: Location | null
  },
  theme: {
    current: 'light' | 'dark' | 'stealth',
    canAccessStealth: boolean,
    tileLayerUrl: string
  }
};

// Theme Context Provider
const ThemeContext = {
  theme: 'light',        // Current theme
  setTheme: (theme) => {},
  canAccessStealth: false, // Premium feature flag
  tileLayerUrl: 'https://...' // Theme-appropriate map tiles
};

// Redux alternative for complex state
const store = configureStore({
  reducer: {
    auth: authSlice,
    search: searchSlice,
    ui: uiSlice
  },
  middleware: [thunk, logger]
});
```

### Data Fetching Strategy

```javascript
// Service layer for API calls
class APIService {
  async searchDatasets(params) {
    const response = await this.request('/datasets/search/', { params });
    return response.data;
  }
  
  async request(endpoint, options = {}) {
    const config = {
      baseURL: process.env.REACT_APP_API_URL,
      headers: {
        'Authorization': `Bearer ${this.getToken()}`,
        'Content-Type': 'application/json'
      },
      ...options
    };
    
    return await axios(endpoint, config);
  }
}

// React Query for caching and synchronization
const { data, isLoading, error } = useQuery(
  ['datasets', searchParams],
  () => apiService.searchDatasets(searchParams),
  {
    staleTime: 5 * 60 * 1000, // 5 minutes
    cacheTime: 10 * 60 * 1000, // 10 minutes
    refetchOnWindowFocus: false
  }
);
```

## Search Architecture

### Multi-Modal Search Strategy

The platform implements three complementary search modes:

#### 1. Text Search
```sql
-- Full-text search using PostgreSQL tsvector
SELECT *, ts_rank(search_vector, plainto_tsquery('english', %s)) as rank
FROM datasets_dataset 
WHERE search_vector @@ plainto_tsquery('english', %s)
ORDER BY rank DESC;
```

#### 2. Spatial Search
```sql
-- PostGIS spatial operations
SELECT *, ST_Distance(bbox, ST_GeomFromText(%s, 4326)) as distance
FROM datasets_dataset 
WHERE ST_DWithin(bbox, ST_GeomFromText(%s, 4326), %s)
ORDER BY distance;
```

#### 3. Semantic Search
```sql
-- Vector similarity using pgvector
SELECT *, 1 - (embedding <=> %s) as similarity
FROM datasets_dataset 
WHERE 1 - (embedding <=> %s) > 0.7
ORDER BY similarity DESC;
```

### Search Pipeline

```python
class SearchPipeline:
    def __init__(self):
        self.text_search = TextSearchEngine()
        self.spatial_search = SpatialSearchEngine()
        self.semantic_search = SemanticSearchEngine()
        self.geocoding_service = GeocodingService()
        
    def search(self, query, filters, location=None):
        results = []
        
        # 1. Location processing with intelligent geocoding
        if location:
            geocoded_location = self.geocoding_service.geocode(
                location, 
                country_code=filters.get('country_code'),
                bbox=filters.get('bbox')
            )
            if geocoded_location:
                filters['geocoded_location'] = geocoded_location
        
        # 2. Determine search strategy
        if self.is_semantic_query(query):
            results = self.semantic_search.search(query, filters)
        elif location or filters.get('geocoded_location'):
            results = self.spatial_search.search(filters.get('geocoded_location'), filters)
        else:
            results = self.text_search.search(query, filters)
            
        # 3. Apply additional filters
        results = self.apply_filters(results, filters)
        
        # 4. Rank and score results
        results = self.rank_results(results, query, filters.get('geocoded_location'))
        
        return results
```

### Geocoding Architecture

The platform includes an advanced geocoding system with multiple provider support:

#### Provider Cascade System
```python
class GeocodingService:
    def __init__(self):
        self.providers = [
            OpenCageProvider(),  # Premium provider first
            NominatimProvider()  # Fallback to free provider
        ]
        
    def geocode(self, query, country_code=None, bbox=None):
        for provider in self.providers:
            try:
                result = provider.geocode(query, country_code, bbox)
                if result and result.confidence >= provider.min_confidence:
                    return self._cache_result(query, result)
            except ProviderException:
                continue  # Try next provider
        return None
```

#### Intelligent Caching
- **Multi-tier caching**: Provider results, negative results, and autocomplete
- **Geographic awareness**: Bbox-aware cache keys prevent duplication
- **TTL management**: Configurable cache lifetimes (1-365 days)
- **Performance monitoring**: Cache hit rate tracking and analytics

### OGC Standards Compliance

The platform implements OGC API - Features specification for standards-based data access:

#### OGC API - Features Implementation
```python
class OGCCollectionsView(APIView):
    def get(self, request):
        collections = [
            {
                "id": "datasets",
                "title": "GIS Datasets",
                "description": "Geospatial dataset metadata collection",
                "extent": {
                    "spatial": {"bbox": [[-180, -90, 180, 90]]},
                    "temporal": {"interval": [["2020-01-01", None]]}
                },
                "links": [
                    {
                        "rel": "items",
                        "type": "application/geo+json",
                        "title": "Dataset Items",
                        "href": f"{base_url}/collections/datasets/items"
                    }
                ]
            }
        ]
        return Response({"collections": collections})
```

#### Standards Supported
- **OGC API - Common**: Landing page, conformance, API definition
- **OGC API - Features**: Collections, items, spatial filtering
- **STAC Specification**: SpatioTemporal Asset Catalog metadata
- **GeoJSON**: RFC 7946 compliant geometry handling

### Intelligent Buffer Sizing

```python
def calculate_search_buffer(location_query, precision_indicators):
    """
    Calculate context-aware buffer sizes based on query characteristics
    """
    if is_postcode(location_query):
        return 2  # 2km for postcodes
    elif is_address(location_query):
        return 1  # 1km for addresses  
    elif is_city(location_query):
        return 25  # 25km for cities
    elif is_region(location_query):
        return 100  # 100km for regions
    else:
        return 10  # 10km default
```

## Network Security Architecture

### Docker Network Isolation

**Frontend Network**:
- Type: Bridge network
- Access: External connectivity allowed
- Services: Nginx, Frontend, API
- Purpose: Handle user-facing traffic

**Backend Network**:
- Type: Bridge network (internal)
- Access: No external connectivity
- Services: PostgreSQL, Redis
- Purpose: Secure data storage and caching

### Service Access Controls

| Service | Network | External Port | Internal Port | Access Control |
|---------|---------|--------------|---------------|----------------|
| Nginx | Frontend | 80, 443 | 80, 443 | Public |
| Frontend | Frontend | 3000 (dev) | 3000 | Dev only |
| API | Frontend/Backend | 8000 (dev) | 8000 | Dev only |
| PostgreSQL | Backend | None | 5432 | Internal only |
| Redis | Backend | None | 6379 | Internal only |

## Security Architecture

### Authentication Flow

```
1. User Registration → Email Verification → Account Activation
2. User Login → JWT Token Generation → Token Storage (HttpOnly Cookie)
3. API Request → Token Validation → User Authorization → Response
4. Token Refresh → Periodic Renewal → Seamless UX
```

### API Key Security

```python
class APIKeyAuthentication:
    def authenticate(self, request):
        api_key = request.META.get('HTTP_AUTHORIZATION', '').replace('Bearer ', '')
        
        if not api_key:
            return None
            
        # Hash the key for database lookup
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        
        try:
            api_key_obj = APIKey.objects.get(key_hash=key_hash, is_active=True)
            return (api_key_obj.user, api_key_obj)
        except APIKey.DoesNotExist:
            raise AuthenticationFailed('Invalid API key')
```

### Data Protection

- **Encryption at Rest**: PostgreSQL TDE for sensitive data
- **Encryption in Transit**: TLS 1.3 for all communications
- **API Key Storage**: Hashed with salt, never stored in plaintext
- **Password Security**: bcrypt with 12 rounds
- **CORS Policy**: Strict origin validation
- **Rate Limiting**: Prevents abuse and DDoS

### Security Headers

```nginx
# Nginx security configuration
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
add_header X-Frame-Options DENY always;
add_header X-Content-Type-Options nosniff always;
add_header X-XSS-Protection "1; mode=block" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline';" always;
```

## Infrastructure Architecture

### Container Orchestration

The platform uses Docker Compose for container orchestration with environment-specific configurations:

#### Development Configuration (docker-compose.override.yml)
- Automatically loaded with `docker-compose up`
- Exposed ports for debugging and development
- Fast health check intervals
- Debug mode enabled
- Volume mounts for hot reloading

#### Production Configuration (docker-compose.prod.yml)
- Explicitly loaded with `-f` flag
- No exposed internal ports
- Strict resource limits
- Multiple replicas for high availability
- Watchtower for automatic updates

### Health Monitoring

All services implement health checks:

| Service | Health Check | Interval | Timeout | Retries |
|---------|-------------|----------|---------|---------|
| PostgreSQL | pg_isready | 10s | 5s | 5 |
| Redis | redis-cli ping | 10s | 3s | 5 |
| API | HTTP /api/users/csrf-token/ | 30s | 10s | 3 |
| Frontend | HTTP / | 30s | 10s | 3 |
| Nginx | HTTP /api/users/csrf-token/ | 30s | 10s | 3 |

### Resource Management

#### Development Resources
| Service | Memory Limit | CPU Limit | Memory Reservation |
|---------|-------------|-----------|-------------------|
| PostgreSQL | 1G | 0.5 | 512M |
| Redis | 256M | 0.25 | 128M |
| API | 1G | 1.0 | 512M |
| Frontend | 1G | 1.0 | 512M |
| Nginx | 256M | 0.25 | 128M |

#### Production Resources
| Service | Memory Limit | CPU Limit | Replicas |
|---------|-------------|-----------|----------|
| PostgreSQL | 4G | 2.0 | 1 |
| Redis | 1G | 0.5 | 1 |
| API | 2G | 2.0 | 3 |
| Frontend | 1G | 1.0 | 2 |
| Nginx | 512M | 0.5 | 2 |

### Containerization Strategy

```yaml
# Docker Compose service definition
services:
  nginx:          # Reverse proxy and static file serving
  frontend:       # React application (build-time optimization)
  api:           # Django application (multiple replicas in production)
  celery:        # Background task workers
  celery-beat:   # Scheduled task coordinator
  db:            # PostgreSQL with PostGIS and pgvector
  redis:         # Cache and message broker
```

### Environment Separation

| Environment | Purpose | Configuration |
|-------------|---------|---------------|
| Development | Local development | Single replica, debug enabled, hot reload |
| Staging | Testing and QA | Production-like, test data, monitoring |
| Production | Live system | Multi-replica, optimised, full monitoring |

### Load Balancing

```nginx
# Nginx upstream configuration for API load balancing
upstream api_backend {
    least_conn;
    server api_1:8000 weight=1 max_fails=3 fail_timeout=30s;
    server api_2:8000 weight=1 max_fails=3 fail_timeout=30s;
    server api_3:8000 weight=1 max_fails=3 fail_timeout=30s;
}

# Health checks
location /health/ {
    access_log off;
    return 200 "healthy\n";
}
```

### Monitoring Stack

```yaml
# Monitoring services (optional addition)
monitoring:
  prometheus:     # Metrics collection
  grafana:       # Visualization and dashboards  
  alertmanager:  # Alert routing and management
  node_exporter: # System metrics
  cadvisor:      # Container metrics
```

## Scalability Considerations

### Horizontal Scaling Points

1. **API Layer**: Multiple Django instances behind load balancer
2. **Worker Layer**: Scale Celery workers based on queue depth
3. **Database**: Read replicas for query distribution
4. **Cache**: Redis cluster for high availability
5. **Frontend**: CDN distribution for static assets

### Performance Optimization

#### Database Optimization
```sql
-- Partitioning for large dataset tables
CREATE TABLE datasets_dataset_y2024 PARTITION OF datasets_dataset
FOR VALUES FROM ('2024-01-01') TO ('2025-01-01');

-- Connection pooling
DATABASES = {
    'default': {
        'ENGINE': 'django.contrib.gis.db.backends.postgis',
        'CONN_MAX_AGE': 600,
        'OPTIONS': {
            'MAX_CONNS': 20,
            'ATOMIC_REQUESTS': True,
        }
    }
}
```

#### Caching Strategy
```python
# Multi-level caching
@cache_result(timeout=300)  # 5-minute cache
def search_datasets(query, filters):
    # Expensive database operation
    return Dataset.objects.filter(...).select_related(...)

# Cache invalidation
@receiver(post_save, sender=Dataset)
def invalidate_dataset_cache(sender, instance, **kwargs):
    cache.delete_pattern('datasets:search:*')
```

#### Query Optimization
```python
# Efficient querysets with select_related and prefetch_related
datasets = Dataset.objects.select_related('source') \
                          .prefetch_related('tags') \
                          .filter(data_type='raster') \
                          .only('id', 'title', 'bbox', 'quality_score')

# Database query analysis
from django.db import connection
print(connection.queries)
```

### Monitoring and Alerting

#### Key Metrics
- **Response Time**: API endpoint performance (target: <200ms)
- **Throughput**: Requests per second (baseline: 100 RPS)
- **Error Rate**: 4xx/5xx responses (target: <1%)
- **Database Performance**: Query execution time (target: <50ms avg)
- **Cache Hit Ratio**: Redis cache effectiveness (target: >80%)

#### Health Checks
```python
def health_check():
    checks = {
        'database': check_database_connection(),
        'redis': check_redis_connection(),
        'external_apis': check_external_services(),
        'disk_space': check_disk_usage(),
        'memory': check_memory_usage()
    }
    
    overall_health = all(checks.values())
    return {
        'status': 'healthy' if overall_health else 'unhealthy',
        'checks': checks,
        'timestamp': timezone.now()
    }
```

This architecture documentation provides a comprehensive overview of the system design, from high-level component interactions down to specific implementation details. The modular design allows for independent scaling and maintenance of different system components while maintaining data consistency and performance.