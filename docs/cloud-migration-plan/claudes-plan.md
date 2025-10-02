# WhatsWhere Platform: Comprehensive Architecture Analysis & Migration Plan

## Current Platform State Analysis

### Existing Architecture Deep Dive

#### Multi-Database Architecture
The platform currently operates with three distinct PostgreSQL databases:
- **Platform Database**: Core GIS data, datasets, search functionality (PostgreSQL/PostGIS)
  - 11M+ Global Gazetteer records
  - Dataset metadata and spatial indexes
  - Semantic embeddings via pgvector
  - Search cache and computed results
- **Billing Database**: Stripe integration, subscriptions, payment records
  - Stripe webhook event tracking
  - Subscription state management
  - Invoice and payment history
- **Users Database**: Currently being deprecated in favor of Supabase
  - No existing user data to migrate
  - Clean slate for Supabase implementation

#### Django Backend Architecture (api/)
The Django application consists of multiple specialized apps:

**Core Apps:**
- **datasets**: Manages GIS dataset metadata, harvesting, and access
  - Models: Dataset, DataSource, HarvestLog, GlobalGazetteer
  - Harvesters: NASA CMR, USGS, Ordnance Survey, OpenStreetMap
  - OS Downloads API integration for UK mapping data
- **search**: Traditional search and geocoding functionality
  - Integration with OpenCage and Nominatim
  - Global gazetteer search with tiered caching
  - Spatial query optimization
- **semantic_search**: AI-powered semantic search
  - LLMSemanticEnrichment service for metadata enhancement
  - EmbeddingService for vector generation
  - ThematicEnrichment for domain categorization
- **billing**: Stripe payment processing
  - StripeService for customer management
  - Subscription synchronization
  - Usage-based billing support
- **users**: To be removed (replaced by Supabase)
  - DataExportService (no longer needed)
  - Authentication middleware (to be replaced)

#### Frontend Architecture (frontend/src/)
React 18.2 SPA with sophisticated components:
- **Authentication**: Currently Django-based, migrating to Supabase
- **Dashboard Components**: UserDashboard, SubscriptionManager, APIKeyManager
- **Data Visualization**: InteractiveMapView, DatasetCard, DataTable
- **Search Interface**: SearchBar with location suggestions, FilterPanel
- **Payment Integration**: Stripe Elements, PaymentCallback handling

#### External Service Dependencies

**AI/ML Services:**
- **Anthropic Claude**: Primary LLM for semantic enrichment
  - Models: claude-3-haiku, claude-3-5-sonnet
  - Used for theme extraction, semantic tagging, domain mapping
- **OpenAI**: Alternative LLM provider
  - Models: gpt-4o, gpt-4o-mini
  - Fallback for semantic processing
- **VoyageAI**: Specialized embedding generation
  - High-quality vector embeddings for semantic search

**Geocoding Services:**
- **OpenCage**: Primary geocoding service
  - Global coverage with confidence scoring
  - Rate limiting: 1 request/second (free tier)
- **Nominatim**: Open-source fallback
  - Self-hosted option available
  - No API key required

**Data Harvesters:**
- **NASA CMR**: Earth observation data
  - Satellite imagery metadata
  - Climate and weather datasets
- **USGS**: Geological survey data
  - Topographic maps
  - Geological surveys
- **Ordnance Survey**: UK national mapping
  - Premium and open data
  - OS Downloads API integration
- **OpenStreetMap**: Collaborative mapping
  - Global coverage
  - Community-contributed data

## Detailed Migration Architecture

### Phase 1: Supabase Foundation (Week 1) - NO USER MIGRATION NEEDED

Since there's no existing user data to migrate, we have a clean slate for Supabase implementation:

#### 1.1 Supabase Project Setup
**Database Schema Creation:**
```sql
-- Complete PII isolation in Supabase
-- User profiles (new, no migration needed)
CREATE TABLE public.user_profiles (
  id UUID REFERENCES auth.users ON DELETE CASCADE PRIMARY KEY,
  full_name TEXT,
  email TEXT UNIQUE NOT NULL,
  organisation TEXT,
  job_title TEXT,
  industry TEXT,
  company_size TEXT,
  
  -- Subscription management
  subscription_tier TEXT DEFAULT 'free',
  subscription_status TEXT DEFAULT 'active',
  subscription_expires TIMESTAMP WITH TIME ZONE,
  stripe_customer_id TEXT UNIQUE,
  stripe_subscription_id TEXT,
  
  -- Usage quotas
  api_quota_monthly INTEGER DEFAULT 1000,
  search_quota_monthly INTEGER DEFAULT 100,
  export_quota_monthly INTEGER DEFAULT 10,
  
  -- Preferences
  email_notifications BOOLEAN DEFAULT true,
  marketing_consent BOOLEAN DEFAULT false,
  
  -- Compliance
  gdpr_consent_date TIMESTAMP WITH TIME ZONE,
  terms_accepted_date TIMESTAMP WITH TIME ZONE,
  
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- API Keys management
CREATE TABLE public.api_keys (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE,
  key_name TEXT NOT NULL,
  key_hash TEXT NOT NULL UNIQUE,
  key_prefix TEXT NOT NULL,
  permissions JSONB DEFAULT '{"read": true, "write": false}',
  rate_limit INTEGER DEFAULT 1000,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  last_used TIMESTAMP WITH TIME ZONE,
  expires_at TIMESTAMP WITH TIME ZONE,
  is_active BOOLEAN DEFAULT true
);

-- Usage tracking
CREATE TABLE public.usage_logs (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE,
  api_key_id UUID REFERENCES api_keys ON DELETE SET NULL,
  endpoint TEXT NOT NULL,
  method TEXT NOT NULL,
  ip_address INET,
  user_agent TEXT,
  response_status INTEGER,
  response_time_ms INTEGER,
  timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

#### 1.2 Row Level Security Configuration
```sql
-- Enable RLS on all tables
ALTER TABLE public.user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.api_keys ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.usage_logs ENABLE ROW LEVEL SECURITY;

-- User can only see/edit their own data
CREATE POLICY "Users manage own profile" ON user_profiles
  USING (auth.uid() = id);

CREATE POLICY "Users manage own API keys" ON api_keys
  USING (auth.uid() = user_id);
```

#### 1.3 Edge Functions Deployment
**Stripe Webhook Handler** (handles all payment events):
- Customer creation and updates
- Subscription lifecycle management
- Payment success/failure handling
- Usage record tracking for metered billing

**Usage Tracking Function** (monitors API usage):
- Real-time usage logging
- Quota enforcement
- Overage detection
- Automatic Stripe metering updates

**Billing Portal Function** (customer self-service):
- Stripe Customer Portal access
- Subscription management
- Payment method updates
- Invoice history

### Phase 2: Railway Infrastructure (Weeks 2-3)

#### 2.1 Django API Service Configuration
**Service Architecture:**
```yaml
Railway Django API:
  Memory: 2GB base → 8GB auto-scale
  CPU: 1 core → 4 cores auto-scale
  Instances: 1 min → 4 max
  
  Auto-scaling triggers:
    - CPU > 70% for 2 minutes
    - Memory > 80% for 2 minutes
    - Response time > 500ms average
    - Active connections > 50
```

**Removed Django Components:**
- users app entirely
- User authentication middleware
- Session management
- PII handling code
- User-related database models

**Remaining Django Scope:**
- Dataset management and metadata
- Search and spatial queries
- Semantic search operations
- Data harvesting orchestration
- OGC standards implementation
- Stripe webhook receiver only

#### 2.2 PostgreSQL Database Service
**Configuration for Railway PostgreSQL:**
```yaml
Platform Database:
  Version: PostgreSQL 15
  Memory: 4GB fixed
  Storage: 50GB SSD (auto-resize to 200GB)
  
  Extensions:
    - PostGIS 3.4 (spatial operations)
    - pgvector 0.5.1 (semantic search)
    - pg_stat_statements (query optimization)
    - postgis_topology
    - fuzzystrmatch
  
  Optimizations:
    - Connection pooling: 100 max connections
    - Shared buffers: 1GB
    - Work memory: 100MB
    - Maintenance work memory: 512MB
    - Random page cost: 1.1 (SSD optimized)
```

**Data Architecture:**
```
Datasets Table (500K+ records):
  - Spatial indexes on geometry columns
  - B-tree indexes on frequently queried fields
  - Partial indexes for filtered queries
  
GlobalGazetteer Table (11M+ records):
  - Optimized spatial indexes
  - Materialized views for common queries
  - Table partitioning by country code
  
Semantic Embeddings:
  - pgvector indexes for similarity search
  - Dimension: 1536 (OpenAI) or 1024 (Voyage)
  - HNSW index for fast retrieval
```

#### 2.3 Worker Services (Scale to Zero)
**Import Worker (10GB memory when active):**
- Handles 11M+ geonames import
- Stream processing for memory efficiency
- Batch size optimization based on memory
- Automatic scaling down after completion

**Harvest Worker (4GB memory when active):**
- Scheduled daily/weekly harvests
- NASA CMR integration
- USGS data updates
- OS Downloads synchronization
- Scales to zero between runs

**Semantic Worker (6GB memory when active):**
- LLM-based enrichment processing
- Embedding generation
- Batch processing for cost efficiency
- GPU acceleration when available

### Phase 3: Frontend Deployment & Integration (Week 3)

#### 3.1 Netlify Deployment Configuration
**Build Optimization:**
```javascript
// Webpack optimization
module.exports = {
  optimization: {
    splitChunks: {
      chunks: 'all',
      cacheGroups: {
        vendor: {
          test: /[\\/]node_modules[\\/]/,
          name: 'vendors',
          priority: 10
        },
        leaflet: {
          test: /[\\/]node_modules[\\/](leaflet|react-leaflet)/,
          name: 'mapping',
          priority: 20
        },
        stripe: {
          test: /[\\/]node_modules[\\/]@stripe/,
          name: 'payments',
          priority: 20
        }
      }
    }
  }
};
```

**CDN Configuration:**
- Static assets: 1 year cache
- API responses: No cache
- HTML: Cache with revalidation
- Images: Lazy loading with responsive sizes

#### 3.2 Supabase Authentication Integration
**Authentication Flow:**
1. User signs up/logs in via Supabase Auth
2. JWT token issued by Supabase
3. Token included in API requests
4. Django validates token with Supabase public key
5. User context established for request

**Frontend Auth Context:**
- Session persistence
- Auto-refresh tokens
- Social auth support (Google, GitHub)
- Magic link authentication
- Multi-factor authentication ready

### Phase 4: Service Integration Details (Week 4)

#### 4.1 Cross-Service Communication
**JWT Token Validation:**
```python
# Django validates Supabase tokens
class SupabaseJWTAuthentication:
    def authenticate(self, request):
        # Extract bearer token
        # Verify with Supabase JWT secret
        # Create lightweight user object
        # No database user record needed
```

**API Gateway Pattern:**
```
Client → Netlify CDN → Django API → Services
                          ↓
                    Supabase (auth check)
                          ↓
                    Railway PostgreSQL
```

#### 4.2 Usage Tracking & Quotas
**Real-time Usage Monitoring:**
- Every API call logged to Supabase
- Quota checked before processing
- Overage handling with grace period
- Automatic tier upgrade prompts

**Quota Enforcement:**
```
Free Tier:
  - 0 API calls (UI only)
  - 100 searches/month
  - 0 exports
  
Starter Tier (£9/month):
  - 1,000 API calls
  - 500 searches
  - 10 exports
  
Professional (£29/month):
  - 5,000 API calls
  - Unlimited searches
  - 100 exports
  
Enterprise (£99/month):
  - 50,000 API calls
  - Unlimited searches
  - Unlimited exports
```

### Phase 5: Performance Optimization (Week 5)

#### 5.1 Caching Strategy
**Multi-tier Caching:**
```
L1 Cache (Browser): 
  - Static assets: 1 year
  - API responses: 5 minutes
  
L2 Cache (CDN/Cloudflare):
  - Geographic distribution
  - Edge caching rules
  - DDoS protection
  
L3 Cache (Redis):
  - Database query results: 1 hour
  - Geocoding results: 30 days
  - Search results: 15 minutes
  
L4 Cache (PostgreSQL):
  - Materialized views: Daily refresh
  - Query plan cache
  - Connection pooling
```

#### 5.2 Database Optimization
**Query Performance:**
- Slow query monitoring (>1s logged)
- EXPLAIN ANALYZE for optimization
- Index usage statistics
- Vacuum and analyze scheduling

**Spatial Query Optimization:**
- Spatial indexes on all geometry columns
- Simplified geometries for overview
- Bounding box pre-filtering
- Distance-based queries with limits

### Phase 6: Monitoring & Observability (Week 6)

#### 6.1 Application Monitoring
**Metrics Collection:**
- Response times (p50, p95, p99)
- Error rates by endpoint
- Database query performance
- Cache hit rates
- API usage by user tier

**Alerting Thresholds:**
```yaml
Critical Alerts:
  - API availability < 99%
  - Response time p95 > 2s
  - Error rate > 5%
  - Database connection exhaustion
  
Warning Alerts:
  - Memory usage > 80%
  - Disk usage > 80%
  - Cache miss rate > 50%
  - Slow queries > 10/minute
```

#### 6.2 Business Metrics
**Usage Analytics:**
- Daily active users
- API calls by endpoint
- Search queries by type
- Dataset access patterns
- Conversion funnel metrics

**Revenue Tracking:**
- MRR by tier
- Churn rate
- Upgrade/downgrade rates
- Usage overage revenue
- Payment failure rates

## Cost Breakdown Analysis

### Detailed Monthly Costs

#### Railway Services
```
Django API Service:
  Base: £5 (platform fee)
  Compute: £10-20 (usage-based)
  Bandwidth: £5-10
  Subtotal: £20-35/month
  
PostgreSQL Database:
  Storage: £15 (50GB SSD)
  Compute: £10-20
  Backups: £5
  Subtotal: £30-40/month
  
Redis Cache:
  Memory: £8 (1GB)
  Operations: £2-5
  Subtotal: £10-15/month
  
Background Workers:
  Scale-to-zero: £5-15 (execution time only)
  Subtotal: £5-15/month
  
TOTAL RAILWAY: £65-105/month
```

#### Supabase Services
```
Supabase Pro Plan:
  Base: £20/month
  Includes:
    - 500K monthly active users
    - 100GB database
    - 250GB bandwidth
    - Unlimited API requests
    - Edge functions
  
Additional Usage:
  - Database: £0.125/GB over 100GB
  - Bandwidth: £0.09/GB over 250GB
  - Storage: £0.021/GB/month
  
TOTAL SUPABASE: £20-40/month
```

#### External Services
```
Netlify (Frontend):
  Free tier: £0
  Pro (if needed): £15/month
  
Cloudflare:
  Free tier: £0
  Pro (if needed): £20/month
  
Stripe:
  2.9% + 30p per transaction
  
AI APIs:
  Anthropic: £20-50/month
  OpenAI: £10-30/month
  
Geocoding:
  OpenCage: £0-20/month
  
TOTAL EXTERNAL: £30-115/month
```

**GRAND TOTAL: £115-260/month**
(vs current estimate of £550-880/month = 70-80% reduction)

## Risk Analysis & Mitigation

### Technical Risks

#### 1. Performance Degradation
**Risk**: Increased latency from service separation
**Mitigation**: 
- Aggressive caching at all levels
- Connection pooling optimization
- CDN for static assets
- Database query optimization

#### 2. Service Integration Complexity
**Risk**: JWT validation failures between services
**Mitigation**:
- Comprehensive integration testing
- Fallback authentication methods
- Service health monitoring
- Circuit breaker patterns

#### 3. Data Consistency
**Risk**: Split between Supabase and Railway databases
**Mitigation**:
- Clear data ownership boundaries
- No cross-database transactions
- Event-driven synchronization
- Regular consistency checks

### Business Risks

#### 1. User Adoption
**Risk**: Users resist new authentication system
**Mitigation**:
- Social login options
- Magic link authentication
- Clear onboarding flow
- Comprehensive documentation

#### 2. Cost Overruns
**Risk**: Usage-based pricing exceeds budget
**Mitigation**:
- Usage monitoring and alerts
- Automatic scaling limits
- Cost allocation tracking
- Regular cost optimization reviews

## Success Metrics

### Technical KPIs
- API response time < 300ms (p95)
- System uptime > 99.9%
- Cache hit rate > 80%
- Database query time < 100ms (p95)
- Zero cold starts

### Business KPIs
- Infrastructure cost < £200/month
- User sign-up conversion > 20%
- API adoption rate > 30%
- Monthly active users growth > 10%
- Churn rate < 5%

## Implementation Timeline

### Week 1: Foundation
- Day 1-2: Supabase project setup
- Day 3-4: Database schema deployment
- Day 5: Edge functions configuration

### Week 2: Railway Setup
- Day 1-2: Django API deployment
- Day 3: PostgreSQL configuration
- Day 4: Redis setup
- Day 5: Worker services deployment

### Week 3: Frontend Migration
- Day 1-2: Authentication integration
- Day 3: API connection updates
- Day 4: Netlify deployment
- Day 5: End-to-end testing

### Week 4: Data & Integration
- Day 1-2: Dataset migration
- Day 3: Gazetteer data import
- Day 4: Search index rebuild
- Day 5: Integration testing

### Week 5: Optimization
- Day 1-2: Performance testing
- Day 3: Cache optimization
- Day 4: Query optimization
- Day 5: Load testing

### Week 6: Production Launch
- Day 1: Final testing
- Day 2: DNS configuration
- Day 3: Monitoring setup
- Day 4: Soft launch
- Day 5: Full production launch

This comprehensive plan provides a clear path forward with no user data migration required, focusing on building a fresh, modern infrastructure optimized for cost and performance.