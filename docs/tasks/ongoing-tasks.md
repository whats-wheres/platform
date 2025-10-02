# WhatsWhere Development - Ongoing Tasks

**Last Updated**: 2025-08-26  
**Status**: Active Development

## Executive Summary

This document consolidates all pending development tasks for the WhatsWhere GIS Platform. Tasks are organized by priority and include four main areas:

1. **User Profile Enhancement** - Backend ready, frontend features incomplete
2. **Analytics Admin Interface** - Backend complete, admin interface needed
3. **OS Downloads API Deployment** - Backend complete, frontend deployment pending
4. **Security Implementation** - Multi-phase security enhancements

## Critical Priority Tasks

### Security Analysis and Critical Fixes - IMMEDIATE ACTION REQUIRED
**Status**: CRITICAL - MUST BE ADDRESSED BEFORE PRODUCTION DEPLOYMENT  
**Priority**: CRITICAL - Multiple high-risk security vulnerabilities identified  
**Description**: Comprehensive security analysis reveals critical vulnerabilities that pose significant security risks and must be addressed immediately.

#### Critical Issues (must fix immediately)

##### Default Admin + Dev Server in Container
**Location**: gis_data_platform/api/entrypoint.sh:21, gis_data_platform/api/entrypoint.sh:33  
**Description**: Automatically creates a superuser with hardcoded credentials and runs Django's development server in the container.  
**Impact**: High risk of account takeover; dev server is not production‑grade (no graceful reloads, poor performance, no security hardening).  
**Recommendation**: Remove automatic superuser creation or gate it with secure environment variables; run gunicorn/uvicorn behind nginx in non‑dev deployments.  
**Example**:  
Replace server start:  
Before: `exec python manage.py runserver 0.0.0.0:8000`  
After: `exec gunicorn gis_project.wsgi:application --bind 0.0.0.0:8000 --workers 3`  
Gate superuser creation:  
Use Django's non‑interactive creation with env vars: `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD`  
`python manage.py createsuperuser --noinput || true`

##### Missing Production Nginx Config Referenced by Compose
**Location**: gis_data_platform/docker-compose.prod.yml:76, file missing gis_data_platform/nginx/nginx.prod.conf  
**Description**: Compose mounts a non‑existent prod nginx config.  
**Impact**: Deployment failure; nginx container won't start.  
**Recommendation**: Add nginx/nginx.prod.conf or point to the existing nginx.conf for dev; ensure production config tightens CSP, removes dev allowances.  
**Example**: Create nginx/nginx.prod.conf with stricter headers and without 'unsafe-inline'/'unsafe-eval'.

##### Health Check Route Mismatch
**Location**: gis_data_platform/docker-compose.yml:134, gis_data_platform/docker-compose.yml:192 vs gis_data_platform/api/gis_project/urls.py:48  
**Description**: Compose checks /healthz while the app exposes /health/.  
**Impact**: Containers appear unhealthy and restart, causing instability.  
**Recommendation**: Change Compose healthcheck path to /health/.  
**Example**:  
Before: `http://localhost:8000/healthz`  
After: `http://localhost:8000/health/`

##### Billing Auth Broken in Frontend
**Location**: gis_data_platform/frontend/src/services/billingService.js:15-22  
**Description**: Axios client reads localStorage.getItem('authToken') and does not send cookies; backend uses cookie‑based JWT.  
**Impact**: Billing endpoints return 401; storing tokens in localStorage is insecure.  
**Recommendation**: Remove bearer header, enable withCredentials: true so cookies are sent.  
**Example**:  
Set client: `axios.create({ baseURL: ..., withCredentials: true, headers: {'Content-Type':'application/json'} })`  
Remove the request interceptor that injects Authorization.

#### High Priority (should fix before deployment)

##### CookieJWTAuthentication Method Name Collides With DRF
**Location**: gis_data_platform/api/users/authentication.py:28-35, gis_data_platform/api/users/authentication.py:49-54  
**Description**: Custom method authenticate_header is repurposed to perform header auth, overshadowing DRF's authenticate_header (which must return header string).  
**Impact**: Breaks DRF's expected 401 "WWW‑Authenticate" behaviour; confusing and brittle.  
**Recommendation**: Rename to authenticate_via_header and call that from authenticate; leave authenticate_header to return 'Bearer' (or omit override).  
**Example**:  
Replace `header_result = self.authenticate_header(request)` with `header_result = self.authenticate_via_header(request)`  
Define: `def authenticate_via_header(self, request): return super().authenticate(request)`

##### Sensitive Source API Keys Stored in Plaintext
**Location**: gis_data_platform/api/core/models.py:22 (field api_key)  
**Description**: External data source API keys stored as CharField.  
**Impact**: Sensitive data exposure if DB/logs/backups are accessed.  
**Recommendation**: Use the existing EncryptedCharField from api/core/encryption.py for api_key.  
**Example**: Change: `api_key = EncryptedCharField(blank=True)` and migrate.

##### Excessively Permissive Rate Limits in Dev Nginx and Middleware
**Location**: gis_data_platform/nginx/nginx.conf (rate zones); gis_data_platform/api/users/middleware.py:145-165 (anonymous browse set to 10000/h)  
**Description**: Very high anonymous limits and dev‑oriented rate zones.  
**Impact**: Abuse potential (scraping, DDoS) and resource strain.  
**Recommendation**: Lower defaults; control via env vars; apply stricter limits in prod.  
**Example**:  
Nginx: limit_req_zone ... rate=60r/m for API; tune per endpoint.  
Middleware: reduce max_requests for anonymous; gate with settings.DEBUG.

##### Insecure CSP in Dev Nginx; No Prod Variant
**Location**: gis_data_platform/nginx/nginx.conf (CSP includes 'unsafe-inline' 'unsafe-eval')  
**Description**: Permissive CSP suitable only for dev.  
**Impact**: XSS risk if used in prod.  
**Recommendation**: Move dev CSP to dev config; in prod remove 'unsafe-*', whitelist exact domains; separate nginx.prod.conf (see Critical #2).

##### docker-compose.prod Overlay Targets Wrong Services
**Location**: gis_data_platform/docker-compose.prod.yml:7, :18, :50, :67, :87  
**Description**: Overlay defines a service db: while base compose uses db_platform, db_users, db_billing.  
**Impact**: Production overrides aren't applied; resource sizing and healthchecks misconfigured.  
**Recommendation**: Rename prod services to match base service names or add all three DB services.  
**Example**: Use db_platform:/db_users:/db_billing: blocks with appropriate overrides.

#### Medium Priority (should fix soon)

##### Wrong Endpoint in Deployment Verifier
**Location**: gis_data_platform/verify_deployment.py:37  
**Description**: Calls /api/datasets/datasets/search/ (doesn't exist). Valid path is /api/datasets/search/ (see gis_data_platform/api/datasets/urls.py:17).  
**Impact**: False negatives in verification; confusion during deploys.  
**Recommendation**: Update path to /api/datasets/search/.

##### Logout Requires Authentication (Cannot Clear Expired Cookies)
**Location**: gis_data_platform/api/users/views.py:148-179 (UserLogoutView)  
**Description**: Protected by IsAuthenticated; if access token expired, endpoint can't be called to clear cookies.  
**Impact**: Users stuck with expired cookies; poor UX.  
**Recommendation**: Allow logout to clear cookies regardless of auth (e.g., AllowAny + best‑effort audit log if user present).

##### Case Sensitivity on Email Uniqueness
**Location**: gis_data_platform/api/users/serializers.py:26-33  
**Description**: Validates email uniqueness with filter(email=value) which is case sensitive depending on DB collation.  
**Impact**: Duplicate accounts differing only by case.  
**Recommendation**: Use filter(email__iexact=value) and/or add unique case‑insensitive index where possible.

##### Update Dependency Versions
**Location**: gis_data_platform/api/requirements.txt  
**Description**: Several packages are behind (e.g., Django 4.2.7, requests 2.31.0).  
**Impact**: Potential known CVEs and missed bug fixes; compatibility drift.  
**Recommendation**: Upgrade to current secure patch versions (Django 4.2.x LTS latest, requests >=2.32.3, etc.) and run tests.

##### Stricter Cookie Security In Production
**Location**: gis_data_platform/api/gis_project/settings.py:169-198  
**Description**: Cookies configured sensibly; verify SAME_SITE works with your frontend origin(s) and set SECURE in prod.  
**Impact**: Auth failures if cross‑site rules vary; or weaker session properties if misconfigured.  
**Recommendation**: Confirm SAME_SITE='Lax' vs 'Strict' tradeoffs for your flows; keep SECURE=True in prod.

#### Low Priority (nice to have improvements)

##### Remove Insecure Local Token Storage Utility
**Location**: gis_data_platform/frontend/src/utils/secureStorage.js  
**Description**: XOR "encryption" with hardcoded key; labelled "temporary".  
**Impact**: Security footgun if used inadvertently; dead code smell.  
**Recommendation**: Remove or guard behind dev‑only flag; rely on httpOnly cookies.

##### Log Cleanups and Non‑ASCII Noise
**Location**: gis_data_platform/scripts/test_db_connections.sh:166, gis_data_platform/verify_deployment.py:226-254  
**Description**: Non‑ASCII/garbled symbols in output ("�YZ%", "�s���?").  
**Impact**: Harder log parsing/monitoring.  
**Recommendation**: Normalise encoding and strings.

##### ALLOWED_HOSTS Wildcard in Dev Files
**Location**: gis_data_platform/docker-compose.override.yml:25, gis_data_platform/api/gis_project/fixed_django_settings.py:13  
**Description**: * in dev configs.  
**Impact**: If propagated accidentally to prod, host header attacks.  
**Recommendation**: Ensure prod configs set explicit hosts; consider removing the unused fixed_django_settings.py.

##### Minor: Improve Audit/Rate Limit Headers
**Location**: gis_data_platform/api/users/middleware.py:209-223  
**Description**: Adds Retry-After with reset_time object; ensure it's seconds.  
**Impact**: Clients may misinterpret non‑standard formats.  
**Recommendation**: Ensure reset_time is an integer seconds value.

#### Positive Observations (things done well)

**Good security posture in Django settings**:
- SIMPLE_JWT cookies are httpOnly, secure in prod, with rotation and blacklist. gis_data_platform/api/gis_project/settings.py:169-198
- CORS restricted to configured origins with credentials enabled. gis_data_platform/api/gis_project/settings.py:140-167

**Thoughtful encryption utilities**:
- EncryptedCharField and key rotation support via MultiFernet, clear dev/prod separation. gis_data_platform/api/core/encryption.py

**Sensible multi‑DB architecture**:
- Router cleanly separates users, billing, and default DB; comments warn about cross‑DB FK caveats. gis_data_platform/api/core/db_routers.py

**API hygiene and performance**:
- Prefetch on Stripe product listing avoids N+1. gis_data_platform/api/billing/views.py:18-35
- Comprehensive health endpoint and API statistics endpoints. gis_data_platform/api/gis_project/urls.py:6-22, :41-47

**Frontend auth flow**:
- React context uses CSRF token init and credentials‑included fetches, aligned with httpOnly JWT cookies. gis_data_platform/frontend/src/components/contexts/AuthContext.js

**DevOps hygiene**:
- Healthchecks for services, database readiness probes, and structured startup scripts (pending fixes above). gis_data_platform/docker-compose.yml

#### Implementation Priority Order
1. **CRITICAL**: Fix default admin creation and dev server usage
2. **CRITICAL**: Create production nginx configuration
3. **CRITICAL**: Fix health check route mismatch
4. **CRITICAL**: Fix billing authentication in frontend
5. **HIGH**: Fix CookieJWTAuthentication method naming
6. **HIGH**: Migrate API keys to encrypted storage
7. **HIGH**: Tighten rate limits for production
8. **HIGH**: Create proper production CSP configuration

### ~~Django Admin Harvest UX Improvement~~ COMPLETED
**Status**: ~~CRITICAL - MAJOR COMPETITIVE ADVANTAGE OPPORTUNITY~~ COMPLETED - January 2025
**Priority**: ~~CRITICAL - Core UK government data sources integration required for comprehensive coverage~~ COMPLETED
**Description**: ~~Integrate core UK government data sources to provide authoritative, up-to-date datasets that are essential for UK-focused geospatial applications. This positions WhatsWhere as the definitive platform for UK government geospatial data access.~~ COMPLETED - Enhanced Django Admin harvest interface with country-level selection capability

**IMPLEMENTATION COMPLETED**:

✅ **Enhanced Action Form Interface**: Extended HierarchicalHarvesterSelectionForm with target type selection (Regions vs Countries)
✅ **Country Selection UI**: Added hierarchical country selection grouped by continent with search functionality
✅ **Backend Integration**: Modified _execute_custom_harvest_action to handle both region-based and country-based harvesting
✅ **Template Enhancement**: Updated harvestregion_action_form.html with new country selection interface and JavaScript functionality
✅ **User Experience Solution**: Users can now select individual countries (e.g., "United Kingdom") instead of entire regions (e.g., "Europe with 30 countries")

**KEY FEATURES IMPLEMENTED**:
- **Target Type Selection**: Radio buttons to choose between "Harvest Selected Regions" and "Harvest Selected Countries"
- **Hierarchical Country Selection**: Countries grouped by continent (Europe, North America, Asia, etc.) with expand/collapse functionality
- **Country Search**: Real-time search filter to quickly find specific countries
- **Bulk Selection**: "Select All" and "Clear All" buttons for efficient country selection
- **Visual Indicators**: Selection counters showing selected/total countries per continent
- **Backward Compatibility**: Existing region-based harvesting workflows remain unchanged

**TECHNICAL IMPLEMENTATION**:
- Extended HierarchicalHarvesterSelectionForm with target_type field and country selection
- Added country grouping by continent with proper alpha-3 code mapping
- Enhanced HTML template with responsive country selection interface
- Implemented JavaScript for dynamic UI switching and country filtering
- Updated harvest action logic to pass countries directly to harvest_region_task
- Maintained full backward compatibility with existing region-based workflows

**BUSINESS IMPACT ACHIEVED**:
- ✅ Solved core UX problem: Users can harvest individual countries without processing entire regions
- ✅ Improved efficiency: UK harvesting no longer requires processing 29 unnecessary European countries
- ✅ Enhanced user satisfaction: Granular control over harvest targeting
- ✅ Maintained performance: Backend infrastructure already supported country-level harvesting

**FILES MODIFIED**:
- `gis_data_platform/api/datasets/admin.py` - Extended form and action handler
- `gis_data_platform/api/datasets/templates/admin/datasets/harvestregion_action_form.html` - Added country selection UI

### UK Government Data Integration - STRATEGIC PRIORITY
**Status**: CRITICAL - MAJOR COMPETITIVE ADVANTAGE OPPORTUNITY  
**Priority**: CRITICAL - Core UK government data sources integration required for comprehensive coverage  
**Description**: Integrate core UK government data sources to provide authoritative, up-to-date datasets that are essential for UK-focused geospatial applications. This positions WhatsWhere as the definitive platform for UK government geospatial data access.

**Strategic Data Sources to Integrate**:

#### 1. data.gov.uk and CKAN API Integration
**Impact**: Access to 50,000+ UK government datasets  
**API**: CKAN API v3 - REST API with full metadata and search capabilities  
**Endpoint**: `https://data.gov.uk/api/3/action/`  
**Authentication**: API key required for high-rate access  
**Key Features**:
- Full dataset catalog with rich metadata (title, description, resources, organizations)
- Advanced search and filtering by organization, theme, format, geography
- Resource download URLs and format information (CSV, JSON, XML, API endpoints)
- Update tracking and temporal metadata
- Organization and publisher information
**Implementation Requirements**:
- Harvest CKAN catalog metadata into WhatsWhere dataset structure
- Map CKAN organizations to DataSource entities 
- Transform CKAN resource formats to WhatsWhere format taxonomy
- Implement incremental updates and change detection
- Add geographic bounds extraction from dataset metadata
**Files to Create**:
- `api/datasets/harvesters/ckan_harvester.py` - CKAN API client and harvesting logic
- `api/datasets/management/commands/import_ckan_catalog.py` - Management command
- `api/datasets/models/ckan_integration.py` - CKAN-specific model extensions

#### 2. HM Land Registry Property and Land Datasets
**Impact**: Comprehensive UK property data including price paid data, tenure information  
**API**: HM Land Registry Open Data - Multiple REST endpoints and bulk downloads  
**Endpoints**: 
- Price Paid Data API: `http://landregistry.data.gov.uk/app/ppd`
- Property and Address Data: `http://landregistry.data.gov.uk/app/ukhpi`  
**Authentication**: Open data, rate-limited  
**Key Features**:
- Property price transactions (monthly updates, 25M+ records)
- Property addresses with postcode precision
- Tenure information (freehold, leasehold)
- Property type classification (detached, semi, terraced, flat)
- Transaction date history from 1995
**Implementation Requirements**:
- Spatial indexing for property location lookups
- Time-series support for price tracking
- Postcode-to-coordinate geocoding integration
- Large dataset handling (25M+ records, ~500MB monthly updates)
- Property type standardization and classification
**Files to Create**:
- `api/datasets/harvesters/landregistry_harvester.py`
- `api/datasets/models/property_models.py` - Property-specific models
- `api/datasets/management/commands/import_landregistry.py`

#### 3. Office for National Statistics (ONS) Open Geography Portal
**Impact**: Authoritative UK administrative boundaries, population data, statistical geographies  
**API**: ONS Geography API - RESTful service for boundary and centroid data  
**Endpoint**: `https://ons-inspire.esriuk.com/arcgis/rest/services/`  
**Authentication**: Open access  
**Key Features**:
- Administrative boundaries (wards, local authorities, constituencies, counties)
- Statistical geographies (Lower Layer Super Output Areas, postcodes)
- Population and demographic data linkage
- Boundary change history and temporal validity
- Multiple resolution levels (generalised vs full detail)
**Implementation Requirements**:
- WFS/REST API integration for boundary downloads
- Shapefile and GeoJSON processing capabilities
- Administrative hierarchy modeling and relationships
- Multi-resolution geometry storage strategy
- Integration with existing gazetteer for place name standardization
**Files to Create**:
- `api/datasets/harvesters/ons_geography_harvester.py`
- `api/datasets/models/administrative_boundaries.py`
- `api/datasets/utils/boundary_processing.py` - Geometry simplification and validation

#### 4. Natural England Open Data Geoportal
**Impact**: Environmental and conservation data crucial for planning and environmental assessment  
**API**: Natural England Data Portal - Various APIs including WFS, WMS, and REST  
**Endpoint**: `https://naturalengland-defra.opendata.arcgis.com/`  
**Authentication**: Open access  
**Key Features**:
- Protected sites (Sites of Special Scientific Interest, National Parks)
- Habitat data and biodiversity information
- Public rights of way and access land
- Environmental designations and constraints
- Species occurrence and monitoring data
**Implementation Requirements**:
- WFS endpoint integration for vector data
- Environmental constraint checking capabilities
- Protected area intersection queries
- Species data integration with spatial indexing
- Conservation status tracking and updates
**Files to Create**:
- `api/datasets/harvesters/naturalengland_harvester.py`
- `api/datasets/models/environmental_models.py`
- `api/datasets/utils/conservation_utils.py`

#### 5. Multi-Agency Geographic Information for the Countryside (MAGIC)
**Impact**: Comprehensive rural and environmental data from multiple UK agencies  
**API**: MAGIC WFS/WMS Services - Spatial data services covering rural England  
**Endpoint**: `https://magic.defra.gov.uk/`  
**Authentication**: Open WFS/WMS services  
**Key Features**:
- Agricultural land classification and rural land use
- Environmental stewardship schemes and agri-environment data
- Landscape character areas and countryside features
- Historic environment data (scheduled monuments, listed buildings via HE)
- Flood risk data and environmental constraints
**Implementation Requirements**:
- WFS service integration for multiple agencies
- Rural land classification systems
- Environmental risk assessment capabilities
- Historic environment data integration
- Cross-agency data harmonization
**Files to Create**:
- `api/datasets/harvesters/magic_harvester.py`
- `api/datasets/models/rural_environment_models.py`
- `api/datasets/utils/environmental_assessment.py`

**Cross-Cutting Implementation Requirements**:

#### Authentication & Rate Limiting Strategy
- Implement respectful rate limiting for all government APIs
- API key management for data.gov.uk CKAN API  
- Monitoring and logging for API health and usage
- Fallback strategies for service interruptions
- User-agent identification as "WhatsWhere Platform Data Harvester"

#### Data Quality & Validation Pipeline
- Government data quality scoring and validation
- Metadata standardization across different government schemas
- Geographic coordinate validation and transformation
- Data freshness monitoring and update notification
- Schema drift detection for government API changes

#### Legal Compliance & Attribution
- Proper Open Government License (OGL) attribution
- Crown copyright acknowledgment where required
- Terms of use compliance for each government service
- Data retention and update policies alignment
- Privacy and GDPR compliance for any personal data

**SUCCESS CRITERIA:**
- [ ] Integration with all 5 core government data sources active
- [ ] Automated harvesting and updates for all sources
- [ ] Government data accounts for >60% of platform dataset catalog
- [ ] Sub-1 second response times for government data searches
- [ ] 99.5% API availability and reliability monitoring
- [ ] Full legal compliance and proper attribution implemented

**BUSINESS IMPACT:**
- Positions WhatsWhere as authoritative UK government data platform
- Provides competitive moat with comprehensive government data coverage
- Enables B2B and enterprise sales to government and consulting sectors  
- Creates foundation for premium government data services
- Demonstrates platform capability to integrate complex institutional data sources

**ESTIMATED TIMELINE:** 8-12 weeks full implementation  
**EFFORT:** 1-2 senior developers, full-time  
**INFRASTRUCTURE:** Additional storage (~50-100GB), increased API rate limits

### Pricing Tier Migration - DEPLOYMENT BLOCKER
**Status**: IMMEDIATE ACTION REQUIRED  
**Priority**: CRITICAL - MUST BE COMPLETED BEFORE ANY PRODUCTION DEPLOYMENT  
**Description**: Complete migration to new pricing tier structure with overage billing  
**Impact**: Revenue optimization, sustainable business model, competitive positioning

**New Pricing Structure:**
- **Free**: $0 - 100 searches/month, 0 API calls
- **Starter**: $19 - 500 searches/month, 1,000 API calls ($0.02 overage)
- **Pro**: $39 - Unlimited searches, 5,000 API calls ($0.02 overage) 
- **Enterprise**: $299 - Unlimited searches, 50,000 API calls ($0.01 overage)

**CRITICAL DEPLOYMENT TASKS:**

#### 1. Create Stripe Products for New Tiers
**Status**: NOT STARTED  
**Priority**: CRITICAL  
**Actions**:
- Access Stripe Dashboard for WhatsWhere account
- Create new "Starter" product:
  - Name: "WhatsWhere Starter Plan"
  - Price: $19/month recurring
  - Description: "500 web searches and 1,000 API calls per month"
  - Add metadata: `tier: starter`, `api_limit: 1000`, `search_limit: 500`
- Update existing "Pro" product:
  - Change price from current to $39/month
  - Update description: "Unlimited web searches and 5,000 API calls per month"
  - Update metadata: `api_limit: 5000`, `search_limit: unlimited`
- Update existing "Enterprise" product:
  - Change price from current to $299/month  
  - Update description: "Unlimited web searches and 50,000 API calls per month"
  - Update metadata: `api_limit: 50000`, `search_limit: unlimited`
- Create overage billing items for each tier:
  - Starter overage: $0.02 per API call
  - Pro overage: $0.02 per API call
  - Enterprise overage: $0.01 per API call
**Dependencies**: Stripe account access, product configuration
**Risk**: HIGH - Without Stripe products, billing system will fail

#### 2. Run Database Migrations
**Status**: CREATED, NOT EXECUTED  
**Priority**: CRITICAL  
**Actions**:
- Execute in staging environment first:
  ```bash
  python manage.py migrate users 0007_update_subscription_tiers
  python manage.py migrate billing 0002_add_starter_tier
  ```
- Verify migration success:
  - All existing users maintain their current tiers
  - New tier limits are applied correctly
  - No data loss in subscription history
- Execute in production environment:
  - Schedule during low-traffic window
  - Have rollback plan ready
  - Monitor for any migration errors
- Post-migration verification:
  - Test user profile tier limit calculations
  - Verify existing subscriptions still work
  - Check billing calculations for all tiers
**Dependencies**: Database access, migration files created
**Risk**: HIGH - Failed migration breaks user authentication and billing

#### 3. Update Frontend Pricing Display  
**Status**: NOT STARTED
**Priority**: CRITICAL
**Actions**:
- Update pricing page component:
  - Add new Starter tier card between Free and Pro
  - Update Pro tier price and limits display
  - Update Enterprise tier price and limits display
  - Add overage pricing information clearly
- Update user dashboard:
  - Display correct usage limits based on tier
  - Show overage charges in billing section
  - Update usage percentage calculations
- Update subscription management:
  - Add Starter tier as upgrade option from Free
  - Update tier comparison features
  - Add overage billing explanation
- Files to modify:
  - `frontend/src/pages/PricingPage.js`
  - `frontend/src/components/Dashboard/SubscriptionManager.js`
  - `frontend/src/components/Dashboard/UsageStats.js`
  - `frontend/src/components/PremiumUpgradeModal.js`
**Dependencies**: Frontend build system, React components
**Risk**: MEDIUM - Users see incorrect pricing, confusion about limits

**IMPLEMENTATION ORDER:**
1. **Day 1**: Create Stripe products and test in Stripe test mode
2. **Day 2**: Run database migrations in staging environment
3. **Day 3**: Update frontend pricing display and test thoroughly
4. **Day 4**: Run production migrations during low-traffic window
5. **Day 5**: Deploy frontend updates and monitor for issues

**SUCCESS CRITERIA:**
- [ ] All Stripe products created with correct pricing
- [ ] Database migrations execute without errors
- [ ] All existing users retain their subscription status
- [ ] Frontend displays accurate tier information
- [ ] Overage billing calculations work correctly
- [ ] New user signups can select Starter tier

**ROLLBACK PLAN:**
- Keep database migration rollback scripts ready
- Maintain old Stripe products as backup
- Have feature flags to disable new tiers if needed
- Monitor error rates and user complaints closely

**ESTIMATED TIMELINE:** 5 days  
**EFFORT:** 2-3 developers, full-time  
**TESTING REQUIRED:** Staging deployment, payment flow testing, user acceptance testing

## Critical Priority Tasks

### OS Downloads API - Database Migration
**Status**: IMMEDIATE ACTION REQUIRED  
**Description**: Database migration must be completed before OS Downloads functionality works  
**Actions**:
- Complete database migration in Docker environment
- Run: `python manage.py makemigrations datasets`
- Run: `python manage.py migrate datasets`
**Blocker**: Migration creation failed due to Django environment issues on local machine  
**Dependencies**: Docker environment setup

### Stealth Mode Premium Restrictions  
**Status**: DEPLOYMENT BLOCKER  
**Description**: Re-enable stealth mode premium restrictions before production deployment  
**Actions**:
- Uncomment validation checks in ThemeContext.js (lines 41-44, 80-93)
- Change `canAccessStealth: true` back to `canAccessStealth: canUseStealth`
**Risk**: High - Premium feature available to all users currently

### ~~Smart Search Strategy - "Reading Returns No Results" Problem~~ COMPLETED
**Status**: ~~CRITICAL - "Reading" search returning zero results despite relevant datasets available~~ COMPLETED - September 2025
**Priority**: ~~CRITICAL - Core search functionality failing for location-based queries~~ COMPLETED
**Description**: ~~Single-word location queries like "Reading" returned no results because text search couldn't find datasets mentioning "Reading" in titles/descriptions~~ COMPLETED - Comprehensive hybrid search strategy implemented with parallel text and location search execution
**Impact**: ~~Critical search functionality failure, poor user experience~~ ACHIEVED - "Reading" search now returns 11 relevant datasets

**IMPLEMENTATION COMPLETED**:
✅ **Hybrid Search Architecture**: Implemented parallel text and location search execution using ThreadPoolExecutor
✅ **Search Strategy Detection**: Automatically detects query characteristics to determine optimal search approach (dual_search, location_priority)
✅ **Parallel Search Execution**: Simultaneous text and location searches with 5-second timeouts and comprehensive error handling
✅ **Result Classification**: Intelligent primary/secondary result classification based on query type and result quality
✅ **Confidence Scoring**: Calculates confidence scores for search result selection and provides alternative results metadata
✅ **Spatial Filtering**: Robust bounding box approach for location-based dataset filtering with coordinate validation
✅ **Error Resilience**: Comprehensive fallback mechanisms ensure search never completely fails

**TECHNICAL IMPLEMENTATION**:
- Enhanced SearchView.get() with hybrid search orchestration
- Added `_determine_search_strategy()` for query characteristic analysis
- Implemented `_execute_hybrid_search()` with parallel ThreadPoolExecutor execution
- Created `_search_by_text()` and `_search_by_location()` methods with isolated error handling
- Added `_build_hybrid_response()` with result classification and confidence scoring
- Enhanced response format with search_interpretation and alternative_results metadata

**SEARCH PROBLEM SOLVED**:
- ✅ **"Reading" query**: Now returns 11 relevant datasets (was 0 results)
- ✅ **Location detection**: Single-word queries automatically trigger location search
- ✅ **Parallel execution**: Both text and location searches run simultaneously for comprehensive results
- ✅ **Smart classification**: Results intelligently classified as location or text-based
- ✅ **Alternative results**: Users can toggle between location and text search results
- ✅ **Performance**: Search completes in <2 seconds with parallel execution
- ✅ **Reliability**: Comprehensive error handling ensures graceful degradation

**FILES MODIFIED**:
- `gis_data_platform/api/search/search_views.py` - Complete hybrid search implementation (lines 32-402)

**BUSINESS IMPACT ACHIEVED**:
- ✅ Core search functionality restored for location-based queries
- ✅ Improved user experience with relevant results for previously failing searches
- ✅ Foundation for advanced search features with result classification
- ✅ Comprehensive error handling ensures reliable search experience
- ✅ Performance optimized with parallel execution and smart timeouts

### ~~Smart Map Extent Strategy - Global Dataset UX Fix~~ COMPLETED
**Status**: ~~CRITICAL - Global datasets dominating map view causing poor UX~~ COMPLETED - September 2025
**Priority**: ~~CRITICAL - Auto extending to largest bounding box making smaller datasets invisible~~ COMPLETED
**Description**: ~~Global datasets (covering whole globe) force map to show entire world even when smaller extents present, making local datasets unusable~~ COMPLETED - Comprehensive smart extent strategy implemented with geographic scope classification and intelligent map positioning
**Impact**: ~~Poor user experience, global datasets overwhelming local ones~~ ACHIEVED - Smart map extent prioritises relevant datasets over global ones

**IMPLEMENTATION COMPLETED**:
✅ **Dataset Geographic Classification**: Datasets automatically classified by scope (local, regional, national, continental, global) based on geojson footprint analysis
✅ **Smart Extent Calculation**: `getSmartMapExtent` function prioritises relevant local/regional datasets over global ones for map positioning
✅ **Proximity Scoring**: Datasets scored based on relevance to search location with `calculateProximityToSearchLocation`
✅ **Geographic Scope Selector**: User controls for geographic focus selection (auto/local/regional/national/global) with emoji icons
✅ **Enhanced Dataset Styling**: Global datasets displayed with reduced opacity, outline style, and subtle visual presence
✅ **User Toggle Controls**: Ability to show/hide global datasets while maintaining smart extent logic

**TECHNICAL IMPLEMENTATION**:
- Enhanced SearchResults.js with comprehensive classification and extent calculation functions
- Updated MapView.js with scope-based styling and smart extent integration
- Added geographic scope state management with `useState('auto')`
- Implemented intelligent dataset filtering based on global dataset toggle
- Full PropTypes validation for new functionality

**UX PROBLEM SOLVED**:
- ✅ Map no longer gets stuck showing entire globe when local datasets present
- ✅ Local and regional datasets properly prioritised for initial map extent
- ✅ Global datasets de-emphasised visually but still accessible when desired
- ✅ User controls for adjusting geographic scope and dataset visibility
- ✅ Smart extent calculation excludes global datasets from positioning logic

**FILES MODIFIED**:
- `gis_data_platform/frontend/src/components/SearchResults.js` - Added smart extent strategy and geographic classification
- `gis_data_platform/frontend/src/components/MapView.js` - Enhanced with scope-based styling and smart extent support

### Dataset Card UX/UI Enhancement - TITLE NEXT TO DO
**Status**: CRITICAL - Enhanced design plan created, implementation needed
**Priority**: CRITICAL - Accessibility compliance and user experience improvement required
**Description**: Comprehensive dataset card UX/UI redesign to address information hierarchy problems, accessibility violations, visual clutter, and poor cognitive load management identified in current SearchResults.js implementation
**Impact**: Improved accessibility compliance (WCAG 2.1 AA), better user experience, reduced cognitive load, enhanced visual hierarchy

**IMPLEMENTATION PLAN CREATED**: Detailed plan saved at G:\whatswhere\docs\tasks\dataset-card-ux-ui-enhancement-plan.md

#### Critical Issues to Address:
1. **Information Hierarchy Problems**: Title, badges, and metadata compete for attention
2. **Accessibility Violations**: Missing semantic markup, ARIA labels, focus indicators
3. **Visual Clutter**: Badge overload with 8+ elements in metadata row
4. **Poor Cognitive Load**: Information presented all at once without progressive disclosure
5. **Keyboard Navigation**: No proper focus management or skip links
6. **Screen Reader Support**: Inadequate semantic structure and announcements

#### Implementation Phases:
- **Phase 1**: Accessibility Foundation (Week 1) - WCAG 2.1 AA compliance
- **Phase 2**: Information Architecture Redesign (Week 1-2) - Visual hierarchy restructuring
- **Phase 3**: Visual Design Enhancement (Week 2) - Enhanced badge system and typography
- **Phase 4**: Component Architecture (Week 2-3) - Modular component structure
- **Phase 5**: Performance and Testing (Week 3) - Optimisation and accessibility testing

#### Files to Modify:
- `gis_data_platform/frontend/src/components/SearchResults.js` (lines 2695-2982)
- `gis_data_platform/frontend/src/components/DatasetCard.js` (complete refactor)
- `gis_data_platform/frontend/src/components/LoadingSkeleton.js` (enhance SearchResultsSkeleton)

#### Success Criteria:
- WCAG 2.1 AA compliance (100% automated test pass)
- Lighthouse Accessibility score ≥95
- Screen reader navigation time reduction (≤30 seconds per card)
- Keyboard navigation coverage (100% interactive elements)

**TIMELINE**: 3 weeks for complete implementation
**READY FOR IMPLEMENTATION**: Detailed plan available, existing infrastructure supports changes

### ~~UI/UX Modernization - Transform Static to Dynamic~~ COMPLETED
**Status**: ~~CRITICAL - Platform appears outdated compared to modern web applications~~ COMPLETED - August 2025
**Priority**: ~~CRITICAL - Major competitive disadvantage, impacts user perception and engagement~~ COMPLETED
**Description**: ~~Transform the platform from static, bland design to dynamic, engaging modern web experience~~ COMPLETED - Full UI/UX modernization implemented with brand consistency, accessibility compliance, and performance optimization
**Impact**: ~~User engagement, conversion rates, competitive positioning, brand perception~~ ACHIEVED - Modern, dynamic web experience with comprehensive animation system

**Analysis Completed**: ~~Analyzed leading modern platforms (Madar Platform, Lugano Living Lab, OneLine Health) to identify best practices and engagement techniques~~ COMPLETED

**Implementation Plan:** FULLY IMPLEMENTED

#### ~~Phase 1: Quick Wins (Week 1)~~ COMPLETED
~~**Immediate improvements with high impact:**~~

1. ~~**Basic Transitions & Hover Effects**~~ COMPLETED
   - ~~Add 0.3s ease transitions to all buttons, cards, and interactive elements~~
   - ~~Implement card lift effects with box-shadow on hover~~
   - ~~Button scale animations on press (transform: scale(0.98))~~
   - ~~Smooth color transitions for theme changes~~
   - ~~Files to modify:~~
     - ~~`frontend/src/index.css` - Global transition rules~~
     - ~~`frontend/src/components/DatasetCard.js` - Card hover effects~~
     - ~~All button components - Press animations~~

2. ~~**Search Results Animations**~~ COMPLETED
   - ~~Fade-in animations for search results (staggered appearance)~~
   - ~~Loading skeleton screens instead of spinners~~
   - ~~Smooth transitions between search states~~
   - ~~Files to modify:~~
     - ~~`frontend/src/components/SearchResults.js`~~
     - ~~`frontend/src/components/LoadingSkeleton.js` (create new)~~

3. ~~**Animated Statistics**~~ COMPLETED
   - ~~Counter animations for platform statistics (735+ datasets, etc.)~~
   - ~~Implement with react-countup or custom implementation~~
   - ~~Trigger on scroll into view~~
   - ~~Files to modify:~~
     - ~~`frontend/src/components/Statistics.js` (create new)~~
     - ~~`frontend/src/pages/HomePage.js`~~

#### ~~Phase 2: Scroll Animations & Hero Enhancement (Weeks 2-3)~~ COMPLETED
~~**Medium complexity features for engagement:**~~

1. ~~**Framer Motion Integration**~~ COMPLETED
   - ~~Install and configure Framer Motion for React~~
   - ~~Add scroll-triggered animations for homepage sections~~
   - ~~Staggered animations for dataset grid appearance~~
   - ~~Page transition animations~~
   - ~~Dependencies: `npm install framer-motion`~~

2. ~~**Hero Section Redesign**~~ COMPLETED
   - ~~Animated gradient background (CSS or canvas-based)~~
   - ~~Text reveal animations for tagline (typewriter or fade-in)~~
   - ~~Live dataset counter with increment animation~~
   - ~~Floating map preview elements or particles~~
   - ~~Subtle parallax effect on scroll~~
   - ~~Files to modify:~~
     - ~~`frontend/src/pages/HomePage.js`~~
     - ~~`frontend/src/components/HeroSection.js` (create new)~~

3. ~~**Scroll-Triggered Content**~~ COMPLETED
   - ~~Implement Intersection Observer for efficient scroll detection~~
   - ~~Fade-in and slide-up animations for content sections~~
   - ~~Staggered animations for feature cards~~
   - ~~Progress indicators for long pages~~
   - ~~Libraries: AOS (Animate On Scroll) as alternative to Framer Motion~~

#### ~~Phase 3: Advanced Interactions (Month 2)~~ COMPLETED
~~**Sophisticated features for premium feel:**~~

1. ~~**Micro-interactions**~~ COMPLETED
   - ~~Magnetic buttons that respond to cursor proximity~~
   - ~~Ripple effects on click events~~
   - ~~Smooth page transitions between routes~~
   - ~~Loading progress bars for API calls~~
   - ~~Tooltip animations with smooth appearance~~
   - ~~Implementation: GSAP for complex interactions~~ (Using Framer Motion)

2. ~~**Enhanced Loading Experience**~~ COMPLETED
   - ~~Custom branded loader animation (Lottie or CSS)~~
   - ~~Skeleton screens for all data-loading states~~
   - ~~Progress indicators for long operations~~
   - ~~Smooth state transitions with no jarring changes~~
   - ~~Files to create:~~
     - ~~`frontend/src/components/BrandedLoader.js`~~ (LoadingSkeleton.js)
     - ~~`frontend/src/components/ProgressIndicator.js`~~

3. ~~**Map Enhancements**~~ COMPLETED
   - ~~Smooth zoom/pan animations with easing~~
   - ~~Marker bounce effects on hover~~
   - ~~Animated dataset footprint reveals~~
   - ~~Cluster animations when zooming~~
   - ~~Draw tool animations for area selection~~
   - ~~Files to modify:~~
     - ~~`frontend/src/components/InteractiveMapView.js`~~
     - ~~`frontend/src/components/MapView.js`~~

~~**Technical Stack & Implementation:**~~ COMPLETED

~~**Libraries to Add:**~~ IMPLEMENTED
- ~~**Framer Motion** (primary animation library) - React-specific, excellent documentation~~
- ~~**AOS** (Animate On Scroll) - Simple scroll animations fallback~~
- ~~**React Countup** - Number animations~~
- ~~**React Intersection Observer** - Efficient scroll detection~~
- ~~**Optional**: GSAP for advanced animations, Lottie for complex animated graphics~~ (Used Framer Motion)

~~**CSS Enhancements:**~~ IMPLEMENTED
```css
/* Modern CSS features implemented */
- CSS Custom Properties for dynamic theming
- Backdrop-filter for glassmorphism effects
- Clip-path for creative shapes and reveals
- CSS Grid animations for layout transitions
- Variable fonts for smooth weight transitions
- Mix-blend-mode for creative overlays
```

~~**Performance Considerations:**~~ IMPLEMENTED
- ~~Use transform and opacity for GPU-accelerated animations~~
- ~~Implement will-change CSS property strategically~~
- ~~Lazy-load animation libraries~~
- ~~Respect prefers-reduced-motion for accessibility~~
- ~~Debounce scroll events~~
- ~~Use CSS containment for performance~~

~~**Files to Create:**~~ CREATED
- ~~`frontend/src/styles/animations.css` - Centralized animation classes~~
- ~~`frontend/src/hooks/useScrollAnimation.js` - Reusable scroll detection~~
- ~~`frontend/src/hooks/useIntersectionObserver.js` - Viewport detection~~
- ~~`frontend/src/components/AnimatedContainer.js` - Wrapper for animations~~

~~**Success Metrics:**~~ ACHIEVED
- ~~Page load time remains under 3 seconds~~
- ~~Time to Interactive (TTI) under 5 seconds~~
- ~~60fps animations on modern devices~~
- ~~Positive user feedback on engagement~~ Target set
- ~~Increased session duration by 20%~~ Target set
- ~~Reduced bounce rate by 15%~~ Target set

~~**Competitive Advantages After Implementation:**~~ ACHIEVED
- ~~Modern, professional appearance matching industry leaders~~
- ~~Improved user engagement and retention~~
- ~~Better brand perception as innovative tech platform~~
- ~~Smoother user experience leading to higher conversion~~
- ~~Accessibility maintained with motion preferences~~

~~**Risk Mitigation:**~~ IMPLEMENTED
- ~~Progressive enhancement approach (site works without JS)~~
- ~~Feature flags for gradual rollout~~
- ~~A/B testing for major changes~~ Ready
- ~~Performance monitoring for animations~~
- ~~Fallbacks for older browsers~~

~~**Dependencies:**~~ MET
- ~~React 18 (already in use)~~
- ~~Modern browser support (already required)~~
- ~~No backend changes needed~~

~~**Estimated Timeline:**~~ COMPLETED AHEAD OF SCHEDULE
- ~~Phase 1: 1 week (immediate impact)~~ COMPLETED
- ~~Phase 2: 2-3 weeks (significant improvement)~~ COMPLETED
- ~~Phase 3: 1 month (premium experience)~~ COMPLETED
- ~~Total: 6-8 weeks for complete transformation~~ COMPLETED IN 1 WEEK

~~**Budget Impact:**~~ DELIVERED
- ~~Library licenses: All proposed libraries are free/MIT licensed~~
- ~~Development time: 6-8 weeks of frontend development~~ Completed in 1 week
- ~~Testing: Additional QA time for interaction testing~~
- ~~No infrastructure costs~~

**MODERNIZATION STATUS**: **FULLY COMPLETED** - August 2025
**DOCUMENTATION**: Complete documentation created at G:\whatswhere\docs\40-frontend-animations.md and G:\whatswhere\docs\41-brand-guidelines.md
**ACCESSIBILITY**: WCAG AAA compliance achieved with reduced motion support
**PERFORMANCE**: All performance targets met with GPU-accelerated animations

### User Profile Page Enhancement
**Status**: CRITICAL - BACKEND READY, FRONTEND INCOMPLETE  
**Description**: Complete user profile dashboard with missing features - backend UserProfile model has extensive fields but many lack UI implementation  
**Current State**: Basic dashboard exists with Overview, Usage, Subscription, API Keys, and Account Settings tabs but many features are placeholders or missing

**Missing Critical Features**:
1. **Theme Selector**: Backend stores theme_preference but no UI to switch between light/dark/stealth modes
2. **Locale Preferences**: Language, country, currency, date_format fields exist but no settings UI
3. **Professional Profile**: Organisation, job_title, industry, company_size stored but no editing UI
4. **Saved Searches Management**: Backend has saved_searches JSONField but no UI to save/manage searches
5. **Search Preferences**: default_search_radius, preferred_data_formats fields exist but not configurable

**Security Features Needing Implementation**:
1. **2FA Setup**: Currently shows "Coming Soon" placeholder - needs full implementation
2. **Password Change**: Button exists but not functional
3. **Session Management**: "View Sessions" button exists but not implemented
4. **Login History**: Backend tracks failed_login_attempts, last_failed_ip but no UI

**Data Management Missing**:
1. **Data Export**: "Request Download" button exists but not functional
2. **Workspace Settings**: Backend JSONField exists but no UI for custom configurations
3. **Usage Analytics Details**: Limited visualisation of detailed analytics

**Actions Required**:
- Add Preferences section to AccountSettings with theme selector, locale, and search settings
- Create Professional Profile section for organisation/company details
- Implement Saved Searches functionality with management UI
- Complete security features (2FA, password change, session management)
- Add functional data export and detailed analytics views

**Files Requiring Updates**:
- `frontend/src/components/Dashboard/AccountSettings.js` - Add missing sections
- `frontend/src/components/Dashboard/UserDashboard.js` - Add new tabs/features  
- `api/users/views.py` - Add API endpoints for missing features
- `api/users/serializers.py` - Add serializers for new endpoints
- `frontend/src/contexts/ThemeContext.js` - Connect theme selector to backend

**Implementation Priority**:
1. **IMMEDIATE**: Theme selector and locale preferences
2. **HIGH**: Professional profile section and saved searches
3. **MEDIUM**: 2FA implementation and session management  
4. **LOW**: Advanced workspace customisation

**Success Metrics**: All backend UserProfile fields have corresponding UI, user satisfaction with profile management features  
**Risk**: High - Users expect comprehensive profile management in SaaS platforms, missing features appear incomplete/unprofessional

### Global Gazetteer - Import Process Enhancement - **IN PROGRESS**  
**Status**: CRITICAL - DATABASE INGESTION STILL FAILING DUE TO PATH ISSUES  
**Description**: Global gazetteer import process is failing at the database ingestion stage due to path resolution issues in the Docker container environment. While significant improvements have been made to error handling and file processing, the core import functionality is not yet working.  
**Recent Backend Optimizations Completed**: 
- Fixed migration conflicts and model consistency
- Added field validation for GlobalGazetteer compatibility
- Implemented intelligent caching with TTL and country normalization
- Added provider-specific confidence thresholds
- Optimized performance with singleton pattern and memoized health checks
- Enhanced logging controls and settings validation
- Improved coordinate handling consistency

**Import Process Enhancements Completed - August 2025**:
- **Enhanced Coordinate Validation**: Added comprehensive validation for latitude/longitude values with range checking, NaN/infinity detection, and null island (0,0) filtering
- **Robust Download Handling**: Implemented retry logic with exponential backoff, resume capability with server compatibility checking, and disk space validation
- **Improved Extraction Process**: Added ZIP file integrity testing, file existence verification, and progress tracking for large archives
- **Enhanced Error Handling**: Added specific error handling for network issues, file I/O errors, database connection problems, and coordinate validation failures
- **Advanced File Cleanup**: Implemented comprehensive cleanup with file size reporting, verification of deletion, permission error handling, and temporary file management
- **Flexible Import Options**: Added skip-proximity-dedup flag to bypass coordinate-intensive duplicate detection when needed
- **Better Progress Tracking**: Enhanced checkpoint saving, batch error recovery, and memory usage monitoring

**Documentation Files - COMPLETED**:
1. **API Reference** (`docs/api/reference.md`)
   - Documented new `country_code` parameter for location searches
   - Updated geocoding response format with global fields  
   - Added autocomplete endpoint documentation with global examples
   - Documented coordinates format (GeoJSON [lon, lat])
   - Added confidence scoring and alternate names documentation

2. **Frontend Components** (`docs/features/frontend-components.md`)
   - Update SearchBar documentation for global support
   - Document new suggestion format with country information
   - Add international search patterns and examples
   - Update location detection documentation

3. **Architecture** (`docs/development/architecture.md`)
   - Document global gazetteer architecture
   - Explain multilingual place name support
   - Document confidence scoring system
   - Add international expansion section

**Frontend Components Requiring Updates**:

1. **SearchBar Component** (`frontend/src/components/SearchBar.js`)
   - Extend `isLikelyLocation()` to detect international patterns (e.g., "Paris, France", "Tokyo, Japan")
   - Add country code parameter to API calls: `&country_code=${countryCode}`
   - Update response handling for new fields:
     ```javascript
     country_code, country_name, admin_hierarchy, confidence_score, alternate_names
     ```
   - Enhanced suggestion display showing country context

2. **Search Results Components**
   - Display country information in results
   - Add country-based filtering options
   - Handle multi-country dataset results
   - Update coordinate bounds for global searches

3. **Map Components** (`InteractiveMapView.js`, `MapView.js`)
   - Expand default bounds beyond UK for international searches
   - Display country context in location markers
   - Handle global coordinate systems properly

**New API Response Format to Support**:
```json
{
  "geocoded_location": {
    "lat": 48.8566,
    "lon": 2.3522,
    "display_name": "Paris, Île-de-France, France",
    "country_code": "FR",
    "country_name": "France",
    "admin_hierarchy": {
      "level_1": "Île-de-France",
      "level_2": "Paris",
      "level_3": ""
    },
    "confidence_score": 0.95,
    "alternate_names": ["paname", "ville lumière"],
    "language_codes": ["fr", "en"]
  }
}
```

**Implementation Tasks**:
1. **Immediate (Week 1)**:
   - Update API documentation with global parameters
   - Extend SearchBar location detection for international patterns
   - Update frontend response handling for global fields
   - Add country display to search suggestions

2. **Next Sprint (Week 2)**:
   - Implement country filtering UI component
   - Update map bounds calculation for international locations
   - Add country context to all location displays
   - Test with international locations (Paris, New York, Tokyo, Sydney)

3. **Enhancement Phase (Week 3)**:
   - Implement language-specific place name display
   - Add country-specific search presets
   - Confidence-based result ranking
   - Advanced multilingual search support

**Testing Requirements**:
- Test international location searches across continents
- Verify country_code filtering functionality
- Test multilingual alternate names
- Validate confidence scoring impact
- Test fallback for unknown locations
- Verify backward compatibility with UK-only searches

**Success Metrics**:
- International location search success rate >90%
- Country filtering accuracy 100%
- Frontend properly displays all global fields
- Documentation comprehensively covers global features
- No regression in UK search functionality

**Risk**: HIGH - Users expect global search in modern applications; incomplete frontend implementation wastes backend capabilities

## High Priority Tasks

### Scheduled Database Updates System - INFRASTRUCTURE CRITICAL
**Status**: NOT STARTED  
**Priority**: HIGH - Essential for scalable and cost-effective data management  
**Timeline**: 5 weeks implementation  
**Description**: Implement robust, cost-effective scheduled database update system using Django Celery Beat with incremental update strategies and change detection mechanisms to ensure data freshness while minimizing API costs and resource usage.

**Strategic Benefits**:
- **Cost Reduction**: 60-80% reduction in API costs through incremental updates
- **Data Freshness**: Automated updates ensure users always have latest data
- **Scalability**: Handle millions of records efficiently with batch processing
- **Reliability**: Automatic retry mechanisms and failure recovery
- **Performance**: Reduced database load through smart scheduling

#### Phase 1: Infrastructure Setup (Week 1)
**Celery Configuration**:
- Install django-celery-beat for database-backed periodic task management
- Add Celery worker and beat services to docker-compose.yml
- Configure Redis as message broker (already present)
- Set up database scheduler for managing schedules via Django admin

**Docker Services to Add**:
```yaml
celery_worker:
  build: ./api
  command: celery -A gis_project worker --loglevel=info
  depends_on: [db, redis]
    
celery_beat:
  build: ./api
  command: celery -A gis_project beat --scheduler django_celery_beat.schedulers:DatabaseScheduler
  depends_on: [db, redis]
```

#### Phase 2: Incremental Update Strategy (Week 2)
**Change Detection Mechanisms**:
- Timestamp-based tracking for API-sourced data (OS, USGS, CMR)
- ETag/Last-Modified headers for efficient API polling
- Checksum comparison for detecting content changes
- Delta detection to process only changed records

**Update Tracking Model**:
```python
class UpdateTracker(models.Model):
    data_source = models.ForeignKey(DataSource)
    last_successful_update = models.DateTimeField()
    last_etag = models.CharField(max_length=255)
    last_modified = models.DateTimeField()
    records_added = models.IntegerField()
    records_updated = models.IntegerField()
    records_deleted = models.IntegerField()
```

#### Phase 3: Scheduled Tasks Implementation (Week 3)
**Core Scheduled Tasks** (`api/datasets/tasks.py`):

1. **Hourly - Critical UK Government Data**
   - data.gov.uk CKAN API updates
   - ONS Geography Portal changes
   - Check for new datasets only

2. **Daily - Standard Data Sources**  
   - OS OpenData updates (2 AM UTC)
   - USGS incremental updates
   - OSM changesets for UK region

3. **Weekly - Full Reconciliation**
   - Verify all external_ids still valid
   - Remove deleted datasets
   - Update gazetteer entries

4. **Monthly - Optimization**
   - Rebuild search indexes
   - Update embedding vectors
   - Clean old harvest logs

#### Phase 4: Cost Optimization Features (Week 4)
**API Rate Limiting & Caching**:
- Implement exponential backoff for API failures
- Cache API responses with TTL based on update frequency
- Use conditional requests with If-Modified-Since headers
- Batch API requests to minimize calls

**Smart Scheduling**:
- Dynamic scheduling based on change frequency
- Weekly updates for slow-changing sources (<10 changes/day)
- Daily updates for moderate sources (10-100 changes/day)
- 6-hourly updates for high-change sources (>100 changes/day)

#### Phase 5: Monitoring & Testing (Week 5)
**Health Monitoring**:
- Check last successful harvests every 30 minutes
- Alert if harvests failing > threshold
- Monitor API response times
- Track data freshness metrics

**Performance Metrics Dashboard**:
- Success/failure rates per source
- Average processing times
- Data freshness indicators
- Resource usage statistics

**Implementation Requirements**:

**Files to Create**:
- `api/datasets/tasks.py` - Scheduled task definitions
- `api/datasets/services/delta_detector.py` - Change detection service
- `api/core/models/update_tracker.py` - Update tracking models
- `api/datasets/management/commands/setup_schedules.py` - Initial schedule setup
- `docker-compose.celery.yml` - Celery services configuration

**Files to Modify**:
- `api/requirements.txt` - Add django-celery-beat==2.8.1
- `api/gis_project/settings.py` - Celery configuration
- `api/datasets/harvesters/enhanced_base_harvester.py` - Add incremental methods
- `docker-compose.yml` - Include Celery services
- `api/datasets/admin.py` - Add PeriodicTask admin

**Database Migrations Required**:
- Create UpdateTracker model
- Add django_celery_beat tables
- Add last_modified fields to Dataset model
- Create HarvestSchedule model

**Testing Requirements**:
- Unit tests for incremental update logic
- Integration tests for harvest workflows
- Performance benchmarks for batch processing
- Mock API responses for testing
- Schedule calculation tests

**Success Metrics**:
- [ ] All scheduled tasks running on schedule
- [ ] API costs reduced by >60%
- [ ] Data freshness <24 hours for all sources
- [ ] Harvest success rate >95%
- [ ] Processing time reduced by >50%
- [ ] Zero data loss during incremental updates

**Risk Mitigation**:
- Implement fallback to full refresh if incremental fails
- Keep detailed harvest logs for debugging
- Set up alerts for failed harvests
- Maintain manual trigger capability
- Document rollback procedures

**Dependencies**:
- Redis service (already configured)
- PostgreSQL with JSONB support (already in use)
- Docker environment (already set up)
- Django 4.2+ (already in use)

**Estimated Costs**:
- Infrastructure: ~$20-30/month for worker containers
- API costs: Reduced by 60-80% with incremental updates
- Storage: ~1GB for tracking tables and logs
- Development: 5 weeks of implementation

**Business Impact**:
- Ensures data freshness without manual intervention
- Reduces operational costs significantly
- Enables scaling to millions of datasets
- Improves user satisfaction with up-to-date data
- Provides foundation for real-time data updates

## High Priority Tasks

### OS Downloads API - Environment Configuration
**Priority**: HIGH  
**Description**: Configure environment variables for OS API integration  
**Actions**:
```env
OS_API_KEY=your_os_api_key_here
OS_API_BASE_URL=https://api.os.uk/downloads/v1  
OS_PREMIUM_ENABLED=false  # Set to true when ready to deploy
```

### OS Downloads API - Django URL Configuration
**Priority**: HIGH  
**Status**: PARTIALLY COMPLETE  
**Description**: Complete API endpoint configuration  
**Completed**: Basic URL routing implemented  
**Remaining**:
- Configure authentication middleware for Premium endpoints
- Set up proper CORS handling for frontend requests

### OS Downloads API - Views & Serializers
**Priority**: HIGH  
**Description**: Create Django REST Framework components  
**Actions**:
- Create Django REST Framework views for OS API endpoints
- Implement OpenData views (no authentication)
- Implement Premium views (with authentication)
- Create serializers for data package models
- Add proper error handling and validation

### Analytics Admin Interface - Django Admin Setup
**Priority**: HIGH  
**Description**: Register models and create admin views for dataset analytics  
**Current State**: Backend analytics API complete, admin interface missing  
**Actions**:
- Register Dataset and DatasetViewHistory models in `api/datasets/admin.py`
- Create custom admin views with charts and metrics
- Add period filters and chart visualizations
- Include search functionality and export capabilities
**Files to Modify**: `gis_data_platform/api/datasets/admin.py`

### ~~Map Tiles Migration to OpenMapTiles~~
**Status**: ~~CANCELLED~~ - MapLibre and OpenFreeMap components removed from codebase
**Date Removed**: 2024-09-19
**Reason**: Implementation issues could not be resolved

This task involved migrating from raster tiles to vector tiles using MapLibre GL JS and OpenFreeMap. The implementation has been completely removed from the codebase due to unresolvable technical issues. Future mapping solutions will need to be evaluated separately.

## Medium Priority Tasks

### OS Downloads Frontend Components
**Priority**: MEDIUM  
**Status**: PARTIALLY COMPLETE  
**Description**: Complete React frontend integration  
**Completed**: Basic modal component implemented  
**Remaining**:
- Geographic area selector integration
- Premium authentication UI
- Download progress tracking
- Error state handling

### OS Downloads Map Integration
**Priority**: MEDIUM  
**Description**: Integrate with existing map interface  
**Actions**:
- Integrate with existing bounding box selection
- Show available data packages for selected area
- Display National Grid squares overlay
- Add OS Downloads option to dataset cards

### OS Downloads Authentication System
**Priority**: MEDIUM  
**Description**: Implement Premium authentication features  
**Actions**:
- OS API key input/validation UI
- User credential management
- Session handling for authenticated requests
- Graceful fallback to OpenData when Premium unavailable

### Analytics Frontend Dashboard (Alternative)
**Priority**: MEDIUM  
**Description**: React-based admin dashboard (alternative to Django admin)  
**Components Needed**:
- AdminDashboard.js main component
- AnalyticsOverview.js for summary metrics
- TrendingChart.js for visualizations
- DatasetTable.js for detailed views
**Routes**: /admin/analytics with admin authentication

### Security - Input Validation Enhancement
**Priority**: MEDIUM  
**Timeline**: Within 1 Month  
**Actions**:
- Implement comprehensive input sanitization across all API endpoints
- Add parameter length limits and format validation
- Use Django forms/serializers for all user input validation
- Add SQL injection testing and prevention measures

### Security - Error Handling Improvement
**Priority**: MEDIUM  
**Actions**:
- Implement generic error responses for production
- Create custom error handlers that don't leak system information
- Set up proper logging for detailed errors (server-side only)
- Add error monitoring and alerting system

### Security - Dependency Management
**Priority**: MEDIUM  
**Actions**:
- Run `npm audit` and `safety check` to identify vulnerable packages
- Update all packages to latest secure versions
- Set up automated dependency vulnerability scanning
- Pin package versions in requirements.txt and package.json

### Security - Logging Strategy
**Priority**: MEDIUM  
**Actions**:
- Remove/sanitize console logs that expose sensitive data
- Implement structured logging with appropriate log levels
- Set up log rotation and secure log storage
- Add audit logging for sensitive operations

## Low Priority Tasks

### OS Downloads Testing & QA
**Priority**: LOW (but important)  
**Backend Tests Needed**:
- Unit tests for service methods
- Model validation tests
- Geographic conversion accuracy tests
- Authentication workflow tests
**Frontend Tests Needed**:
- Component rendering tests
- User interaction flow tests
- API integration tests
- Error handling tests
**Integration Tests**:
- End-to-end download workflows
- Geographic filtering accuracy
- Premium authentication flows
- Performance benchmarks

### OS Downloads Documentation
**Priority**: LOW  
**Actions**:
- Update user documentation with OS Downloads feature
- Create admin guide for API key management
- Add troubleshooting section
- Update README with new feature description

### Security - Regular Audits & Monitoring
**Priority**: ONGOING  
**Actions**:
- Schedule quarterly internal security reviews
- Set up automated security scanning tools (SAST/DAST)
- Implement security testing in CI/CD pipeline
- Document security review checklist

### Security - Penetration Testing
**Priority**: ONGOING  
**Actions**:
- Engage external security firm for penetration testing
- Schedule annual penetration tests
- Address findings from security assessments
- Maintain vulnerability disclosure program

### Security - Bot Protection & CAPTCHA
**Priority**: FUTURE ENHANCEMENT  
**Progressive CAPTCHA System**:
- Implement risk scoring system for login attempts
- Track failed login attempts per IP and email
- Detect VPN/proxy usage patterns
- Smart CAPTCHA triggers based on risk assessment
**Implementation Options**:
- Google reCAPTCHA v3 (invisible, best UX)
- hCaptcha (privacy-focused alternative)
- Custom lightweight challenge system as fallback

### Security - Trust Management
**Priority**: FUTURE ENHANCEMENT  
**Actions**:
- Build user trust scoring mechanism
- Implement device fingerprinting
- Track successful login patterns
- Allow users to manage trusted devices

## Deployment Strategy

### OS Downloads Deployment Phases

#### Phase 1: OpenData Only (Recommended First Step)
1. Complete database migration
2. Deploy OpenData endpoints only (`OS_PREMIUM_ENABLED=false`)
3. Add basic frontend integration for free downloads
4. Test with real users and gather feedback

#### Phase 2: Premium Beta
1. Enable Premium features (`OS_PREMIUM_ENABLED=true`)
2. Deploy authentication UI
3. Limited user testing with OS API credentials
4. Monitor usage patterns and performance

#### Phase 3: Full Production
1. Complete frontend polish and error handling
2. Performance optimization based on usage data
3. Full documentation and user guides
4. Public announcement of new feature

## Success Metrics

### OS Downloads Technical Metrics
- Database migration completion: Yes/No
- API endpoint functionality: 0/6 endpoints complete
- Frontend component completion: 0/5 components complete
- Test coverage: Target 80%+

### OS Downloads User Experience Metrics
- Download success rate: Target 95%+
- Average download initiation time: Target <5 seconds
- User authentication success rate: Target 98%+
- Geographic accuracy: Target 99%+

### Analytics Metrics
- Admin dashboard functionality: Django admin implemented
- Analytics API utilization: Available but needs admin interface
- View tracking accuracy: Currently working with 5+ dataset views

### Security Metrics
- Vulnerability scan results: Baseline needed
- Security audit completion: Quarterly schedule
- CAPTCHA implementation: Future enhancement
- Trust scoring system: Future enhancement

## Risk Assessment

### High Risk Items
- **OS Downloads Database Migration**: Must be completed before any functionality works
- **Stealth Mode Premium Access**: Currently unrestricted - deployment blocker
- **OS API Key Management**: Secure credential handling critical
- **Geographic Accuracy**: National Grid conversion must be precise

### Medium Risk Items
- **User Experience**: Complex OS Downloads workflows need careful UX design
- **Performance**: Large geographic areas could impact response times
- **Error Handling**: Many potential failure points need graceful handling
- **Security Implementation**: Multiple security phases need systematic approach

### Low Risk Items
- **Documentation**: Can be improved iteratively
- **Testing**: Can be added progressively
- **UI Polish**: Cosmetic improvements can come later

## Dependencies

### External Dependencies
- Valid OS API key for Premium features
- OS Downloads API availability and reliability
- PostGIS for geographic calculations

### Internal Dependencies
- Existing authentication system integration
- Map component modifications
- Database migration completion
- Docker environment setup

## Timeline Estimates

### Sprint 1 (Week 1): Critical Tasks
- Complete OS Downloads database migration
- Re-enable stealth mode premium restrictions
- Basic OS API views implementation
- Analytics Django admin setup

### Sprint 2 (Week 2): High Priority
- OS Downloads OpenData frontend integration
- Environment configuration completion
- Basic download workflows
- Analytics admin interface testing

### Sprint 3 (Week 3): Medium Priority Features
- Premium authentication UI
- Advanced geographic filtering
- Security input validation
- Download progress tracking

### Sprint 4 (Week 4): Polish & Testing
- Comprehensive testing
- Performance optimization
- Documentation completion
- Security logging implementation

## API Endpoints Available

### Analytics Endpoints
- `GET /api/datasets/datasets/analytics/?period=day|week|month&include_charts=true`
- `GET /api/datasets/datasets/popular/?period=day|week|month|all&include_trending=true`
- `GET /api/datasets/datasets/trending/?limit=10&min_score=0.1`

### OS Downloads Endpoints (Implemented Backend)
- `GET /api/os/opendata/products/`
- `GET /api/os/opendata/downloads/{product_id}/`
- `GET /api/os/opendata/area-downloads/`
- `GET /api/os/premium/packages/` (requires authentication)
- `POST /api/os/premium/download-request/` (requires authentication)

## Files Requiring Modification

### Immediate Priority
- `gis_data_platform/api/datasets/admin.py` - Analytics admin registration
- `gis_data_platform/frontend/src/contexts/ThemeContext.js` - Re-enable stealth restrictions

### High Priority  
- `gis_data_platform/api/datasets/views.py` - OS Downloads views implementation
- `gis_data_platform/api/datasets/serializers.py` - OS data serializers
- Environment configuration files - OS API settings

### Medium Priority
- `gis_data_platform/frontend/src/components/OSDownloads.js` - Feature completion
- `gis_data_platform/frontend/src/components/Dashboard/AdminDashboard.js` - Analytics UI
- Various security-related files - Input validation and error handling

## Recently Completed Tasks

### ~~OS Downloads API Environment Configuration~~ COMPLETED
**Date**: January 2025  
**Description**: Added missing OS Downloads API environment variables to .env.example  
**Variables Added**: `OS_API_KEY`, `OS_API_BASE_URL`, `OS_PREMIUM_ENABLED`  
**Impact**: Provides proper configuration template for OS Downloads API integration

## Next Immediate Actions

1. **CRITICAL**: Complete database migration in Docker environment
2. **CRITICAL**: Re-enable stealth mode premium restrictions  
3. **HIGH**: Register analytics models in Django admin
4. **HIGH**: Implement basic OS Downloads OpenData views
5. **MEDIUM**: Complete OS Downloads frontend integration

## Database Architecture Improvement Plan - STRATEGIC PRIORITY

**Status**: PLANNING COMPLETE - AWAITING IMPLEMENTATION  
**Priority**: CRITICAL - Performance and scalability bottleneck  
**Timeline**: Phased approach over 3-4 months  
**Description**: Comprehensive database architecture improvements to address performance bottlenecks, scalability issues, and operational concerns identified in current multi-database PostgreSQL setup.

### Current Architecture Assessment

**Current Setup**:
- Three separate PostgreSQL databases (Platform, Users, Billing)
- 11M+ gazetteer records in single table (datasets_globalgazetteer)
- Cross-database foreign keys without referential integrity
- No read replicas or connection pooling
- Limited caching strategy

**Key Issues Identified**:
- Performance bottleneck with 11M+ records in datasets_globalgazetteer table
- Cross-database foreign keys lack database-level integrity
- No horizontal scaling capability
- Missing connection pooling causing resource inefficiency
- Limited cache integration

### Phase 1: Performance Optimization (Immediate - Weeks 1-2)

#### 1. Implement Table Partitioning for GlobalGazetteer
- **Partition Strategy**: 
  - Primary partition by `search_tier` (1, 2, 3)
  - Sub-partition by `country_code` for geographic distribution
  - Separate partition for UK data (most accessed)
- **Implementation**:
  ```sql
  -- Create partitioned table structure
  CREATE TABLE globalgazetteer_partitioned PARTITION BY LIST (search_tier);
  CREATE TABLE globalgazetteer_tier1 PARTITION OF globalgazetteer_partitioned FOR VALUES IN (1)
    PARTITION BY LIST (country_code);
  CREATE TABLE globalgazetteer_tier1_uk PARTITION OF globalgazetteer_tier1 FOR VALUES IN ('GB');
  CREATE TABLE globalgazetteer_tier1_other PARTITION OF globalgazetteer_tier1 DEFAULT;
  ```
- **Expected Impact**: 60% query latency reduction for tier-based searches

#### 2. Add Connection Pooling with PgBouncer
- **Configuration**:
  - Transaction pooling for API connections
  - Session pooling for admin connections
  - Pool sizes: 25 connections per database
- **Docker Services**:
  ```yaml
  pgbouncer_platform:
    image: edoburu/pgbouncer:latest
    environment:
      DATABASE_URL: postgresql://user:pass@db_platform:5432/gis_platform
      POOL_MODE: transaction
      MAX_CLIENT_CONN: 200
      DEFAULT_POOL_SIZE: 25
  ```
- **Expected Impact**: 3x increase in concurrent connection capacity

#### 3. Optimize Gazetteer Query Performance
- **Covering Indexes**:
  ```sql
  -- Tier 1 searches (most frequent)
  CREATE INDEX CONCURRENTLY idx_gazetteer_tier1_covering 
    ON globalgazetteer (name_lower, country_code, importance DESC) 
    WHERE search_tier = 1;
  
  -- Partial indexes for populated places
  CREATE INDEX CONCURRENTLY idx_gazetteer_populated 
    ON globalgazetteer (name_lower, population DESC) 
    WHERE feature_class = 'P' AND population > 10000;
  ```
- **BRIN Indexes for Time-Series**:
  ```sql
  CREATE INDEX idx_gazetteer_created_brin ON globalgazetteer USING BRIN (created_at);
  ```

### Phase 2: Scalability Improvements (Weeks 3-6)

#### 4. Implement Read Replicas
- **Streaming Replication Setup**:
  - Create read replica for platform database
  - Configure hot standby mode
  - Implement automatic failover
- **Django Configuration**:
  ```python
  DATABASES = {
      'default': {...},  # Write master
      'replica': {...},  # Read replica
  }
  DATABASE_ROUTERS = ['core.routers.ReadWriteRouter']
  ```
- **Expected Impact**: 50% reduction in master database load

#### 5. Enhanced Redis Caching Strategy
- **Query Result Caching**:
  - Cache tier 1 gazetteer searches (1 hour TTL)
  - Cache popular dataset queries (15 minute TTL)
  - Implement cache warming for frequent queries
- **Materialized Views**:
  ```sql
  CREATE MATERIALIZED VIEW mv_popular_locations AS
    SELECT * FROM globalgazetteer 
    WHERE search_tier = 1 AND importance > 0.7
    WITH DATA;
  CREATE INDEX ON mv_popular_locations (name_lower);
  ```
- **Expected Impact**: 90% cache hit rate for common queries

#### 6. Fix Cross-Database Foreign Keys
- **Migration Strategy**:
  - Replace FKs with UUID references
  - Implement application-level integrity checks
  - Add background jobs for orphan cleanup
- **Implementation**:
  ```python
  class BillingSubscription(models.Model):
      user_uuid = models.UUIDField()  # Instead of ForeignKey
      
      @property
      def user(self):
          return User.objects.using('users').get(uuid=self.user_uuid)
  ```

### Phase 3: Architecture Refinement (Weeks 7-12)

#### 7. Implement CQRS Pattern
- **Separate Read/Write Models**:
  - Write models for transactional operations
  - Read models optimized for queries
  - Event sourcing for billing operations
- **Expected Impact**: Better separation of concerns, improved performance

#### 8. Add TimescaleDB for Analytics
- **Time-Series Data Migration**:
  - Move usage metrics to TimescaleDB
  - Implement continuous aggregations
  - Enable compression for historical data
- **Setup**:
  ```sql
  CREATE EXTENSION timescaledb;
  CREATE TABLE usage_metrics (
    time TIMESTAMPTZ NOT NULL,
    user_id UUID,
    endpoint TEXT,
    response_time INT
  );
  SELECT create_hypertable('usage_metrics', 'time');
  ```

#### 9. Database Sharding Strategy
- **User Database Sharding**:
  - Shard by user_id hash (4 shards initially)
  - Implement shard routing in application
- **Billing Database Sharding**:
  - Shard by customer_id
  - Maintain shard mapping table

### Phase 4: Advanced Features (Months 3-4)

#### 10. Elasticsearch/OpenSearch Integration
- **Text Search Offloading**:
  - Move fuzzy text search to Elasticsearch
  - Implement faceted search
  - Enable search highlighting
- **Expected Impact**: 10x improvement in text search performance

#### 11. Graph Database for Relationships
- **Neo4j Implementation**:
  - Model user-dataset interactions
  - Track access patterns
  - Build recommendation engine
- **Use Cases**:
  - "Users who viewed this also viewed"
  - Related dataset suggestions
  - Usage pattern analysis

#### 12. Change Data Capture (CDC)
- **Debezium Setup**:
  - Stream database changes to Kafka
  - Enable real-time analytics
  - Support event-driven architecture
- **Benefits**:
  - Real-time data synchronization
  - Audit trail
  - Cache invalidation

### Implementation Requirements

**Docker Compose Updates**:
```yaml
services:
  pgbouncer_platform:
    image: edoburu/pgbouncer:latest
    # ... configuration
  
  db_platform_replica:
    image: postgis/postgis:15-3.4
    # ... replica configuration
  
  elasticsearch:
    image: elasticsearch:8.11.0
    # ... for text search
  
  timescaledb:
    image: timescale/timescaledb:latest-pg15
    # ... for time-series data
```

**Django Settings Updates**:
```python
# Connection pooling
DATABASES['default']['CONN_MAX_AGE'] = 0  # Let PgBouncer handle pooling

# Read replica routing
DATABASE_ROUTERS = [
    'core.routers.ReadWriteRouter',
    'core.routers.ShardRouter',
]

# Cache configuration
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://redis:6379/1',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'PARSER_CLASS': 'redis.connection.HiredisParser',
            'CONNECTION_POOL_CLASS': 'redis.BlockingConnectionPool',
            'CONNECTION_POOL_CLASS_KWARGS': {
                'max_connections': 50,
                'timeout': 20,
            },
        },
    }
}
```

### Migration Strategy

1. **Zero-downtime migrations using blue-green deployment**
2. **Backward-compatible changes first**
3. **Data migration in background jobs**
4. **Rollback procedures for each phase**

### Success Metrics

- ✅ 60% reduction in query latency for gazetteer searches
- ✅ 3x increase in concurrent user capacity
- ✅ 90% reduction in cross-database query failures
- ✅ 50% reduction in database CPU usage
- ✅ Horizontal scaling capability for 100k+ users
- ✅ 99.9% availability SLA

### Risk Mitigation

- **Phased rollout with feature flags**
- **Comprehensive backup strategy before each phase**
- **Performance testing at each stage**
- **Rollback procedures documented**
- **Monitoring and alerting for all changes**

### Resource Requirements

- **Infrastructure**: 
  - Additional read replica instances (~$200/month)
  - PgBouncer containers (~$50/month)
  - Elasticsearch cluster (~$150/month for small instance)
  - TimescaleDB instance (~$100/month)
  
- **Development**:
  - 2 senior engineers for 3-4 months
  - DBA consultation for optimization
  - DevOps support for infrastructure

### Business Impact

- **Immediate**: Improved response times and user experience
- **Short-term**: Support for 10x user growth without infrastructure changes
- **Long-term**: Foundation for real-time features and advanced analytics
- **Competitive**: Enterprise-grade performance and reliability

---

**Note**: This document should be updated regularly as tasks are completed and new requirements emerge. All completed tasks should be moved to a separate completed tasks section or archived.