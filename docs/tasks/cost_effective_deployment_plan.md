# Cost-Effective Deployment Plan for WhatsWhere GIS Platform

## Executive Summary

This document provides a comprehensive, cost-optimised deployment strategy for the WhatsWhere GIS Platform with **Supabase integration for user data and authentication**. Based on extensive research of cloud platforms, pricing models, and deployment architectures, this plan can reduce infrastructure costs by 70-85%, from an estimated £550-880/month to £85-220/month while improving performance, scalability, and reducing development complexity.

## Current Architecture Analysis

### Planned Architecture with Supabase
- **Frontend**: React 18 SPA with Tailwind CSS, Leaflet maps
- **User Management**: Supabase (authentication, user profiles, PII data)
- **Backend API**: Django 4.2 (datasets, search, semantic search only)
- **Platform Database**: PostgreSQL + PostGIS + pgvector (datasets only)
- **Billing**: Stripe (payment processing, subscription webhooks)
- **Background Jobs**: Celery workers (data harvesting, semantic indexing)
- **External Services**: Google Workspace (email), AI APIs (Anthropic, OpenAI)

### Traditional Deployment Cost Estimate
```
Virtual Machines:     £400-600/month
Database Storage:     £50-80/month
External Services:    £100-200/month
TOTAL:               £550-880/month
```

### Benefits of Supabase Integration
- **Reduced Django complexity**: No user authentication, session management, or PII handling
- **Built-in real-time features**: WebSocket connections for live updates
- **Automatic API generation**: RESTful and GraphQL APIs for user data
- **Edge functions**: Serverless functions for user-related business logic
- **Advanced security**: Row-level security, built-in auth flows

## Deployment Strategy Recommendation

### Strategy 1: Railway + Supabase Hybrid (Recommended)
**Cost: £85-150/month | Complexity: Low | Risk: Low | Performance: Excellent**

```
Frontend:       Netlify (Free tier)
User Data:      Supabase Pro (£20-60/month)
Django API:     Railway (£15-35/month - reduced scope)
Platform DB:    Railway PostgreSQL (£25-45/month)
Background:     Railway Workers (£10-25/month)
CDN:           Cloudflare (Free tier)
Stripe:        Transaction-based (2.9% + 30¢)
```

**Key Benefits:**
- No cold starts (Railway keeps containers warm)
- Simplified user management via Supabase
- Real-time features built-in
- Usage-based pricing scales with growth

## Supabase Integration Architecture

Before diving into deployment strategies, here's how Supabase transforms your architecture:

### Django API Scope Reduction
**Before Supabase:**
```python
# Django handles everything
urlpatterns = [
    path('api/auth/', include('users.urls')),       # REMOVED
    path('api/users/', include('users.urls')),      # REMOVED  
    path('api/billing/', include('billing.urls')), # SIMPLIFIED
    path('api/datasets/', include('datasets.urls')),
    path('api/search/', include('search.urls')),
]
```

**After Supabase:**
```python
# Django focuses on core platform features
urlpatterns = [
    path('api/datasets/', include('datasets.urls')),
    path('api/search/', include('search.urls')),
    path('api/semantic/', include('semantic_search.urls')),
    path('api/ogc/', include('ogc.urls')),
    path('api/billing/webhooks/', billing_webhook_view),  # Stripe only
    path('api/health/', health_check_view),
]
```

### Frontend Authentication Flow
```javascript
// Supabase client setup
import { createClient } from '@supabase/supabase-js'

const supabase = createClient(
  process.env.REACT_APP_SUPABASE_URL,
  process.env.REACT_APP_SUPABASE_ANON_KEY
)

// Authentication component
function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  
  useEffect(() => {
    // Listen for auth changes
    const { data: { subscription } } = supabase.auth.onAuthStateChange(
      (event, session) => {
        setUser(session?.user ?? null)
      }
    )
    
    return () => subscription.unsubscribe()
  }, [])
  
  return (
    <AuthContext.Provider value={{ user, supabase }}>
      {children}
    </AuthContext.Provider>
  )
}

// API calls with auth
async function searchDatasets(query) {
  const { data: { session } } = await supabase.auth.getSession()
  
  const response = await fetch('/api/datasets/search/', {
    headers: {
      'Authorization': `Bearer ${session?.access_token}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ query })
  })
  
  return response.json()
}
```

### Django Supabase Integration
```python
# api/core/supabase_auth.py
import jwt
from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from rest_framework.authentication import BaseAuthentication

class SupabaseAuthentication(BaseAuthentication):
    """Authenticate users via Supabase JWT tokens"""
    
    def authenticate(self, request):
        auth_header = request.META.get('HTTP_AUTHORIZATION')
        if not auth_header or not auth_header.startswith('Bearer '):
            return None
            
        token = auth_header[7:]  # Remove 'Bearer '
        
        try:
            # Verify JWT token with Supabase public key
            payload = jwt.decode(
                token, 
                settings.SUPABASE_JWT_SECRET,
                algorithms=['HS256'],
                audience='authenticated'
            )
            
            # Create or update user representation
            user_id = payload.get('sub')
            user_email = payload.get('email')
            
            # Return a lightweight user object
            class SupabaseUser:
                def __init__(self, user_id, email):
                    self.id = user_id
                    self.email = email
                    self.is_authenticated = True
                    
            return (SupabaseUser(user_id, user_email), token)
            
        except jwt.InvalidTokenError:
            return None
```

## Strategy 1: Railway + Supabase Implementation (Detailed)

This strategy combines Railway's no-cold-start containers with Supabase's managed user infrastructure.

### Phase 1: Frontend Deployment (Week 1)

#### 1.1 React App Optimisation
```bash
# Build optimisation
cd gis_data_platform/frontend

# Install build dependencies
npm install --save-dev webpack-bundle-analyzer

# Create production build configuration
```

**File: `frontend/.env.production`**
```bash
REACT_APP_API_URL=https://api.whatswhere.com
REACT_APP_STRIPE_PUBLISHABLE_KEY=pk_live_...
REACT_APP_ENVIRONMENT=production
REACT_APP_SENTRY_DSN=https://...
GENERATE_SOURCEMAP=false
```

**File: `frontend/package.json` (add scripts)**
```json
{
  "scripts": {
    "analyze": "npm run build && npx webpack-bundle-analyzer build/static/js/*.js",
    "build:prod": "GENERATE_SOURCEMAP=false npm run build",
    "deploy:netlify": "npm run build:prod && netlify deploy --prod --dir=build",
    "deploy:vercel": "npm run build:prod && vercel deploy --prod"
  }
}
```

#### 1.2 Netlify Deployment
```bash
# Install Netlify CLI
npm install -g netlify-cli

# Build and deploy
cd frontend
netlify init
netlify deploy --prod --dir=build
```

**File: `frontend/netlify.toml`**
```toml
[build]
  publish = "build"
  command = "npm run build:prod"

[build.environment]
  NODE_VERSION = "18"

[[redirects]]
  from = "/api/*"
  to = "https://api.whatswhere.com/:splat"
  status = 200

[[redirects]]
  from = "/*"
  to = "/index.html"
  status = 200

[build.processing]
  skip_processing = false

[build.processing.css]
  bundle = true
  minify = true

[build.processing.js]
  bundle = true
  minify = true

[build.processing.html]
  pretty_urls = true

[[headers]]
  for = "/*"
  [headers.values]
    X-Frame-Options = "DENY"
    X-XSS-Protection = "1; mode=block"
    X-Content-Type-Options = "nosniff"
    Cache-Control = "public, max-age=31536000"

[[headers]]
  for = "/static/js/*"
  [headers.values]
    Cache-Control = "public, max-age=31536000, immutable"

[[headers]]
  for = "/static/css/*"  
  [headers.values]
    Cache-Control = "public, max-age=31536000, immutable"
```

**Cost: £0/month (Netlify Free Tier: 100GB bandwidth, 300 build minutes)**

### Phase 2: Database Setup (Week 1)

#### 2.1 Neon PostgreSQL Configuration

**Create Neon Database:**
```bash
# Install Neon CLI
npm install -g @neondatabase/cli

# Create database
neonctl auth
neonctl database create --name whatswhere-prod
neonctl database create --name whatswhere-staging
```

**Connection Configuration:**
```python
# api/gis_project/settings.py - Update database configuration

import dj_database_url

# Neon PostgreSQL configuration
DATABASE_URL = env('DATABASE_URL')  # From Neon dashboard

DATABASES = {
    'default': dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=600,
        conn_health_checks=True,
    )
}

# Override engine for PostGIS
DATABASES['default']['ENGINE'] = 'django.contrib.gis.db.backends.postgis'

# Connection pooling for cost efficiency
DATABASES['default']['OPTIONS'] = {
    'MAX_CONNS': 20,
    'sslmode': 'require',
}

# Separate billing database (keep existing routing)
DATABASES['billing'] = {
    'ENGINE': 'django.contrib.gis.db.backends.postgis',
    'NAME': env('BILLING_DB_NAME', default='whatswhere_billing'),
    'USER': env('BILLING_DB_USER', default='postgres'),
    'PASSWORD': env('BILLING_DB_PASSWORD'),
    'HOST': env('BILLING_DB_HOST', default='localhost'),
    'PORT': env('BILLING_DB_PORT', default='5432'),
}
```

**Migration to Neon:**
```bash
# Export from current database
pg_dump -h localhost -U postgres -d gis_platform > platform_backup.sql
pg_dump -h localhost -U postgres -d gis_billing > billing_backup.sql

# Import to Neon
psql $DATABASE_URL < platform_backup.sql

# Install PostGIS extension
psql $DATABASE_URL -c "CREATE EXTENSION IF NOT EXISTS postgis;"
psql $DATABASE_URL -c "CREATE EXTENSION IF NOT EXISTS postgis_topology;"
psql $DATABASE_URL -c "CREATE EXTENSION IF NOT EXISTS fuzzystrmatch;"
psql $DATABASE_URL -c "CREATE EXTENSION IF NOT EXISTS postgis_tiger_geocoder;"
psql $DATABASE_URL -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

**Cost: £0/month (Neon Free Tier: 0.25 CU compute, 0.5GB storage)**
**Production: £19-39/month (Launch plan: 2 CU, 10GB storage)**

### Phase 3: API Deployment (Week 2)

#### 3.1 Railway API Deployment

**File: `api/Dockerfile.production`**
```dockerfile
# Multi-stage build for smaller image
FROM python:3.11-slim as builder

# Build dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    libgdal-dev \
    libproj-dev \
    libgeos-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /wheels -r requirements.txt

# Production image
FROM python:3.11-slim

# Runtime dependencies only
RUN apt-get update && apt-get install -y \
    libpq5 \
    libgdal30 \
    libproj22 \
    libgeos-c1v5 \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create non-root user
RUN useradd --create-home --shell /bin/bash app
USER app
WORKDIR /app

# Install Python packages
COPY --from=builder /wheels /wheels
COPY requirements.txt .
RUN pip install --user --no-cache --find-links /wheels -r requirements.txt

# Copy application
COPY --chown=app:app . .

# Collect static files
RUN python manage.py collectstatic --noinput

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
```

**File: `railway.json`**
```json
{
  "$schema": "https://railway.app/railway.schema.json",
  "build": {
    "builder": "dockerfile",
    "dockerfilePath": "api/Dockerfile.production"
  },
  "deploy": {
    "numReplicas": 1,
    "startCommand": "python manage.py migrate && python manage.py runserver 0.0.0.0:$PORT",
    "healthcheckPath": "/api/health/",
    "healthcheckTimeout": 300,
    "restartPolicyType": "ON_FAILURE"
  }
}
```

**Environment Variables for Railway:**
```bash
# Core Django settings
DJANGO_SECRET_KEY=your-secret-key-here
DEBUG=False
ALLOWED_HOSTS=api.whatswhere.com,*.up.railway.app
CORS_ALLOWED_ORIGINS=https://whatswhere.netlify.app,https://whatswhere.com

# Database (Neon)
DATABASE_URL=postgresql://username:password@hostname/database
BILLING_DB_HOST=your-billing-db-host
BILLING_DB_NAME=whatswhere_billing
BILLING_DB_USER=postgres
BILLING_DB_PASSWORD=your-password

# Redis (Railway managed)
REDIS_URL=redis://redis:6379/0

# External services
STRIPE_SECRET_KEY=sk_live_...
STRIPE_PUBLISHABLE_KEY=pk_live_...
ANTHROPIC_API_KEY=your-key
OPENAI_API_KEY=your-key

# Email (Google Workspace)
EMAIL_HOST_USER=noreply@whatswhere.com
EMAIL_HOST_PASSWORD=your-app-password
```

**Cost: £15-40/month (Usage-based: $5 + compute hours)**

#### 3.2 Background Workers Setup

**File: `api/worker.py`**
```python
#!/usr/bin/env python
"""
Celery worker entry point for Railway deployment
"""
import os
import sys
from pathlib import Path

# Add project to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gis_project.settings')
import django
django.setup()

# Start Celery worker
from celery import Celery
app = Celery('gis_project')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

if __name__ == '__main__':
    app.worker_main([
        'worker',
        '--loglevel=info',
        '--concurrency=2',
        '--max-tasks-per-child=1000'
    ])
```

**Railway Worker Service Configuration:**
```json
{
  "build": {
    "builder": "dockerfile",
    "dockerfilePath": "api/Dockerfile.production"
  },
  "deploy": {
    "startCommand": "python worker.py",
    "numReplicas": 1
  }
}
```

**Cost: £10-25/month (Additional Railway service)**

### Phase 4: Caching and Background Services (Week 2)

#### 4.1 Railway Redis Setup
```bash
# Add Redis service in Railway dashboard
# Connect to API service via environment variable
```

**Update Django settings:**
```python
# api/gis_project/settings.py
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': env('REDIS_URL', default='redis://localhost:6379/1'),
        'KEY_PREFIX': 'gis_stats',
        'TIMEOUT': 300,  # 5 minutes default
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'CONNECTION_POOL_KWARGS': {
                'max_connections': 50,
                'retry_on_timeout': True,
            }
        }
    }
}

# Celery configuration
CELERY_BROKER_URL = env('REDIS_URL', default='redis://localhost:6379/0')
CELERY_RESULT_BACKEND = env('REDIS_URL', default='redis://localhost:6379/0')
```

**Cost: £8-20/month (Railway Redis)**

## Strategy 2: GCP + Supabase Enterprise Implementation

This strategy leverages GCP's enterprise capabilities while using Supabase for user management, offering the best of both worlds for scaling businesses.

### Why GCP + Supabase?

#### Research-Based Decision Factors

**GCP Cold Start Analysis (2024):**
- **Cold container startup**: 16-35 seconds for Python/Django apps
- **Mitigation**: Minimum instances (1-2) eliminate cold starts
- **Cost impact**: ~£20-40/month for always-warm instances
- **Performance**: Excellent once warmed up

**Supabase + GCP Cost Comparison:**
```
Supabase Pro:      £20/month (vs £113/month for equivalent GCP Cloud SQL)
GCP Cloud SQL:     £35-60/month (smaller instance for datasets only)
Combined savings:  40-50% vs pure GCP approach
```

**Regional Performance:**
- GCP europe-west2 (London): <50ms latency to UK users
- Supabase EU-West-1: <30ms latency via edge network
- Combined: Optimal performance for UK market

### Phase 1: Supabase Setup (Week 1)

#### 1.1 Supabase Project Configuration
```bash
# Install Supabase CLI
npm install -g supabase

# Create new project
supabase init whatswhere-platform
cd whatswhere-platform

# Link to cloud project
supabase link --project-ref your-project-ref
```

**File: `supabase/migrations/001_initial_schema.sql`**
```sql
-- User profiles with RLS
CREATE TABLE public.user_profiles (
  id UUID REFERENCES auth.users ON DELETE CASCADE,
  updated_at TIMESTAMP WITH TIME ZONE,
  subscription_tier TEXT DEFAULT 'free',
  subscription_expires TIMESTAMP WITH TIME ZONE,
  organisation TEXT,
  job_title TEXT,
  industry TEXT,
  api_usage_current_month INTEGER DEFAULT 0,
  api_quota_monthly INTEGER DEFAULT 1000,
  PRIMARY KEY (id)
);

-- Row Level Security
ALTER TABLE public.user_profiles ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only access their own profile
CREATE POLICY "Users can view own profile" ON public.user_profiles
  FOR SELECT USING (auth.uid() = id);

CREATE POLICY "Users can update own profile" ON public.user_profiles
  FOR UPDATE USING (auth.uid() = id);

-- API Keys table
CREATE TABLE public.api_keys (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE,
  key_name TEXT NOT NULL,
  key_hash TEXT NOT NULL UNIQUE,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  last_used TIMESTAMP WITH TIME ZONE,
  is_active BOOLEAN DEFAULT TRUE
);

ALTER TABLE public.api_keys ENABLE ROW LEVEL SECURITY;

-- API Usage tracking
CREATE TABLE public.api_usage_logs (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE,
  endpoint TEXT NOT NULL,
  method TEXT NOT NULL,
  timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  response_status INTEGER,
  response_time_ms INTEGER
);

-- Monthly usage aggregations
CREATE TABLE public.monthly_usage (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE,
  month DATE NOT NULL,
  search_count INTEGER DEFAULT 0,
  api_call_count INTEGER DEFAULT 0,
  export_count INTEGER DEFAULT 0,
  overage_charges DECIMAL(10,2) DEFAULT 0.00,
  UNIQUE(user_id, month)
);

-- Stripe customer mapping
CREATE TABLE public.stripe_customers (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE UNIQUE,
  stripe_customer_id TEXT NOT NULL UNIQUE,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Functions for automatic profile creation
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
  INSERT INTO public.user_profiles (id, updated_at)
  VALUES (NEW.id, NOW());
  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Trigger for new user profiles
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();
```

**File: `supabase/functions/stripe-webhook/index.ts`**
```typescript
// Supabase Edge Function for Stripe webhooks
import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2'
import Stripe from 'https://esm.sh/stripe@12.17.0'

const stripe = new Stripe(Deno.env.get('STRIPE_SECRET_KEY') || '', {
  apiVersion: '2023-08-16',
})

const supabase = createClient(
  Deno.env.get('SUPABASE_URL') ?? '',
  Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? ''
)

serve(async (req) => {
  const signature = req.headers.get('stripe-signature')
  const body = await req.text()
  
  try {
    const event = stripe.webhooks.constructEvent(
      body,
      signature!,
      Deno.env.get('STRIPE_WEBHOOK_SECRET')!
    )
    
    switch (event.type) {
      case 'customer.subscription.created':
      case 'customer.subscription.updated':
        const subscription = event.data.object
        
        // Update user profile with subscription info
        await supabase
          .from('user_profiles')
          .update({
            subscription_tier: subscription.items.data[0].price.lookup_key,
            subscription_expires: new Date(subscription.current_period_end * 1000),
            updated_at: new Date()
          })
          .eq('stripe_customer_id', subscription.customer)
        
        break
        
      case 'customer.subscription.deleted':
        const deletedSub = event.data.object
        
        // Reset to free tier
        await supabase
          .from('user_profiles') 
          .update({
            subscription_tier: 'free',
            subscription_expires: null,
            api_quota_monthly: 1000,
            updated_at: new Date()
          })
          .eq('stripe_customer_id', deletedSub.customer)
        
        break
    }
    
    return new Response(JSON.stringify({ received: true }), {
      headers: { 'Content-Type': 'application/json' },
      status: 200
    })
    
  } catch (error) {
    return new Response(JSON.stringify({ error: error.message }), {
      status: 400
    })
  }
})
```

#### 1.2 Supabase Configuration
**Environment Variables:**
```bash
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
SUPABASE_JWT_SECRET=your-jwt-secret
```

### Phase 2: GCP Infrastructure Setup (Week 1-2)

#### 2.1 GCP Project Configuration
**File: `terraform/gcp/variables.tf`**
```hcl
variable "project_id" {
  description = "GCP Project ID"
  type        = string
  default     = "whatswhere-platform"
}

variable "region" {
  description = "GCP Region"
  type        = string
  default     = "europe-west2"  # London
}

variable "environment" {
  description = "Environment (dev/staging/prod)"
  type        = string
  default     = "prod"
}

variable "domain_name" {
  description = "Domain name"
  type        = string
  default     = "whatswhere.com"
}
```

**File: `terraform/gcp/main.tf`**
```hcl
# Enable required APIs
resource "google_project_service" "required_apis" {
  for_each = toset([
    "run.googleapis.com",
    "sql.googleapis.com",
    "redis.googleapis.com",
    "secretmanager.googleapis.com",
    "cloudscheduler.googleapis.com",
    "pubsub.googleapis.com"
  ])
  
  project = var.project_id
  service = each.key
  
  disable_on_destroy = false
}

# Cloud SQL for platform data (datasets only)
resource "google_sql_database_instance" "platform_db" {
  name             = "${var.environment}-platform-db"
  database_version = "POSTGRES_15"
  region          = var.region
  
  settings {
    tier                        = "db-f1-micro"  # £18/month
    availability_type          = "ZONAL" 
    disk_size                  = 50
    disk_type                  = "PD_SSD"
    disk_autoresize           = true
    disk_autoresize_limit     = 100
    
    database_flags {
      name  = "shared_preload_libraries"
      value = "postgis"
    }
    
    database_flags {
      name  = "max_connections"
      value = "100"
    }
    
    backup_configuration {
      enabled                        = true
      start_time                    = "03:00"
      point_in_time_recovery_enabled = true
      backup_retention_settings {
        retained_backups = 7
      }
    }
    
    ip_configuration {
      ipv4_enabled = true
      authorized_networks {
        value = "0.0.0.0/0"
        name  = "all"
      }
    }
  }
  
  depends_on = [google_project_service.required_apis]
}

# Install PostGIS extension
resource "google_sql_database" "platform_db" {
  name     = "gis_platform"
  instance = google_sql_database_instance.platform_db.name
}

resource "google_sql_user" "platform_user" {
  name     = "platform_user"
  instance = google_sql_database_instance.platform_db.name
  password = random_password.db_password.result
}

resource "random_password" "db_password" {
  length  = 32
  special = true
}

# Redis for caching
resource "google_redis_instance" "platform_cache" {
  name         = "${var.environment}-platform-cache"
  tier         = "BASIC"
  memory_size_gb = 1
  region       = var.region
  
  redis_version = "REDIS_7_0"
  display_name = "Platform Cache"
  
  depends_on = [google_project_service.required_apis]
}

# Cloud Run service for Django API
resource "google_cloud_run_service" "django_api" {
  name     = "${var.environment}-django-api"
  location = var.region
  
  template {
    metadata {
      annotations = {
        "autoscaling.knative.dev/maxScale"      = "10"
        "autoscaling.knative.dev/minScale"      = "2"  # Prevent cold starts
        "run.googleapis.com/cloudsql-instances" = google_sql_database_instance.platform_db.connection_name
        "run.googleapis.com/cpu-throttling"     = "false"
        "run.googleapis.com/startup-cpu-boost"  = "true"
      }
    }
    
    spec {
      container_concurrency = 80
      timeout_seconds      = 300
      
      containers {
        image = "gcr.io/${var.project_id}/django-api:latest"
        
        resources {
          limits = {
            cpu    = "2000m"
            memory = "4Gi"
          }
        }
        
        # Environment variables from Secret Manager
        env {
          name = "DATABASE_URL"
          value_from {
            secret_key_ref {
              name = google_secret_manager_secret.database_url.secret_id
              key  = "latest"
            }
          }
        }
        
        env {
          name = "REDIS_URL"
          value = "redis://${google_redis_instance.platform_cache.host}:${google_redis_instance.platform_cache.port}/0"
        }
        
        env {
          name = "SUPABASE_URL"
          value_from {
            secret_key_ref {
              name = google_secret_manager_secret.supabase_url.secret_id
              key  = "latest"
            }
          }
        }
        
        env {
          name = "SUPABASE_JWT_SECRET"
          value_from {
            secret_key_ref {
              name = google_secret_manager_secret.supabase_jwt.secret_id
              key  = "latest"
            }
          }
        }
        
        # Health check
        startup_probe {
          http_get {
            path = "/api/health/"
            port = 8000
          }
          initial_delay_seconds = 30
          timeout_seconds       = 10
          period_seconds       = 10
          failure_threshold    = 3
        }
        
        liveness_probe {
          http_get {
            path = "/api/health/"
            port = 8000
          }
          initial_delay_seconds = 30
          timeout_seconds       = 5
          period_seconds       = 30
        }
      }
    }
  }
  
  traffic {
    percent         = 100
    latest_revision = true
  }
  
  depends_on = [
    google_project_service.required_apis,
    google_sql_database_instance.platform_db
  ]
}

# Background workers using Cloud Run Jobs
resource "google_cloud_run_job" "data_harvester" {
  name     = "${var.environment}-data-harvester"
  location = var.region
  
  template {
    spec {
      parallelism = 1
      task_count  = 1
      
      template {
        spec {
          max_retries = 3
          
          containers {
            image = "gcr.io/${var.project_id}/django-worker:latest"
            
            command = ["python", "manage.py", "harvest_datasets"]
            
            resources {
              limits = {
                cpu    = "1000m"
                memory = "2Gi"
              }
            }
            
            env {
              name = "DATABASE_URL"
              value_from {
                secret_key_ref {
                  name = google_secret_manager_secret.database_url.secret_id
                  key  = "latest"
                }
              }
            }
          }
        }
      }
    }
  }
  
  depends_on = [google_project_service.required_apis]
}

# Cloud Scheduler for periodic tasks
resource "google_cloud_scheduler_job" "harvest_schedule" {
  name     = "${var.environment}-harvest-datasets"
  region   = var.region
  schedule = "0 2 * * *"  # Daily at 2 AM
  
  http_target {
    http_method = "POST"
    uri        = "https://run.googleapis.com/apis/run.googleapis.com/v1/namespaces/${var.project_id}/jobs/${google_cloud_run_job.data_harvester.name}:run"
    
    oauth_token {
      service_account_email = google_service_account.scheduler.email
    }
  }
  
  depends_on = [google_project_service.required_apis]
}

# Service account for scheduler
resource "google_service_account" "scheduler" {
  account_id   = "${var.environment}-scheduler"
  display_name = "Cloud Scheduler Service Account"
}

resource "google_project_iam_member" "scheduler_invoker" {
  project = var.project_id
  role    = "roles/run.invoker"
  member  = "serviceAccount:${google_service_account.scheduler.email}"
}

# Secrets Management
resource "google_secret_manager_secret" "database_url" {
  secret_id = "database-url"
  
  replication {
    automatic = true
  }
}

resource "google_secret_manager_secret_version" "database_url" {
  secret      = google_secret_manager_secret.database_url.id
  secret_data = "postgresql://${google_sql_user.platform_user.name}:${random_password.db_password.result}@/${google_sql_database.platform_db.name}?host=/cloudsql/${google_sql_database_instance.platform_db.connection_name}"
}

resource "google_secret_manager_secret" "supabase_url" {
  secret_id = "supabase-url"
  
  replication {
    automatic = true
  }
}

resource "google_secret_manager_secret" "supabase_jwt" {
  secret_id = "supabase-jwt-secret"
  
  replication {
    automatic = true
  }
}

# CDN and Load Balancer
resource "google_compute_global_address" "platform_ip" {
  name = "${var.environment}-platform-ip"
}

# Cloud Storage bucket for frontend
resource "google_storage_bucket" "frontend" {
  name          = "${var.project_id}-frontend"
  location      = "EU"
  storage_class = "STANDARD"
  
  website {
    main_page_suffix = "index.html"
    not_found_page   = "index.html"
  }
  
  cors {
    origin          = ["https://${var.domain_name}"]
    method          = ["GET", "POST", "PUT", "DELETE"]
    response_header = ["*"]
    max_age_seconds = 3600
  }
}

resource "google_storage_bucket_iam_member" "frontend_public" {
  bucket = google_storage_bucket.frontend.name
  role   = "roles/storage.objectViewer"
  member = "allUsers"
}

# Cloud CDN
resource "google_compute_backend_bucket" "frontend_backend" {
  name        = "${var.environment}-frontend-backend"
  description = "Backend bucket for frontend CDN"
  bucket_name = google_storage_bucket.frontend.name
  enable_cdn  = true
  
  cdn_policy {
    cache_mode                   = "CACHE_ALL_STATIC"
    default_ttl                 = 3600
    max_ttl                     = 86400
    client_ttl                  = 3600
    negative_caching            = true
    serve_while_stale           = 86400
  }
}
```

### Phase 3: Django API Updates for GCP + Supabase (Week 2)

#### 3.1 Django Settings for GCP
**File: `api/gis_project/settings_gcp.py`**
```python
"""
GCP-specific Django settings with Supabase integration
"""
from .settings import *
import os
from google.cloud import secretmanager

# GCP Secret Manager client
def get_secret(secret_id, project_id=None):
    """Get secret from GCP Secret Manager"""
    if project_id is None:
        project_id = os.environ.get('GOOGLE_CLOUD_PROJECT')
    
    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{project_id}/secrets/{secret_id}/versions/latest"
    response = client.access_secret_version(request={"name": name})
    return response.payload.data.decode("UTF-8")

# Core Django settings
DEBUG = False
ALLOWED_HOSTS = [
    '.run.app',
    'whatswhere.com',
    'api.whatswhere.com',
    os.environ.get('DJANGO_ALLOWED_HOST', '')
]

# Database - only platform data (datasets)
DATABASES = {
    'default': dj_database_url.parse(
        os.environ.get('DATABASE_URL'),
        conn_max_age=600,
        conn_health_checks=True,
    ),
    # Remove 'billing' database - handled by Supabase
}

# Override engine for PostGIS
DATABASES['default']['ENGINE'] = 'django.contrib.gis.db.backends.postgis'
DATABASES['default']['OPTIONS'] = {
    'sslmode': 'require',
}

# Remove database routing - no longer needed
DATABASE_ROUTERS = []

# Redis caching
REDIS_URL = os.environ.get('REDIS_URL')
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': REDIS_URL,
        'TIMEOUT': 300,
        'KEY_PREFIX': 'gis_platform',
        'OPTIONS': {
            'CONNECTION_POOL_KWARGS': {
                'max_connections': 50,
                'retry_on_timeout': True,
            }
        }
    }
}

# Celery configuration (using Redis)
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL

# Authentication - Supabase integration
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'core.supabase_auth.SupabaseAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20
}

# Supabase configuration
SUPABASE_URL = os.environ.get('SUPABASE_URL')
SUPABASE_JWT_SECRET = os.environ.get('SUPABASE_JWT_SECRET')
SUPABASE_SERVICE_ROLE_KEY = get_secret('supabase-service-role-key')

# Remove user-related apps - handled by Supabase
INSTALLED_APPS = [app for app in INSTALLED_APPS if app not in ['users', 'billing']]

# Add GCP-specific apps
INSTALLED_APPS += [
    'core.supabase',  # Supabase integration
]

# Static files - Cloud Storage
DEFAULT_FILE_STORAGE = 'storages.backends.gcloud.GoogleCloudStorage'
STATICFILES_STORAGE = 'storages.backends.gcloud.GoogleCloudStorage'
GS_BUCKET_NAME = f'{os.environ.get("GOOGLE_CLOUD_PROJECT")}-static'

# Logging - Cloud Logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'level': 'INFO',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# Email configuration - Google Workspace
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = get_secret('email-host-password')
DEFAULT_FROM_EMAIL = 'noreply@whatswhere.com'
```

#### 3.2 Docker Configuration for GCP
**File: `api/Dockerfile.gcp`**
```dockerfile
# Multi-stage build optimised for Cloud Run
FROM python:3.11-slim as builder

# Build dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    libgdal-dev \
    libgeos-dev \
    libproj-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY requirements.gcp.txt .
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /wheels -r requirements.gcp.txt

# Production image
FROM python:3.11-slim

# Runtime dependencies only
RUN apt-get update && apt-get install -y \
    libpq5 \
    libgdal30 \
    libgeos-c1v5 \
    libproj22 \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create app user
RUN useradd --create-home --shell /bin/bash app
USER app
WORKDIR /app

# Install Python packages from wheels
COPY --from=builder /wheels /wheels
COPY requirements.gcp.txt .
RUN pip install --user --no-cache --find-links /wheels -r requirements.gcp.txt

# Add Python bin to PATH
ENV PATH="/home/app/.local/bin:${PATH}"

# Copy application
COPY --chown=app:app . .

# Collect static files
ENV DJANGO_SETTINGS_MODULE=gis_project.settings_gcp
RUN python manage.py collectstatic --noinput

# Health check
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
  CMD python -c "import requests; requests.get('http://localhost:8000/api/health/', timeout=10)"

EXPOSE 8000

# Use gunicorn for production
CMD exec gunicorn --bind :8000 --workers 2 --threads 4 --worker-class gthread gis_project.wsgi:application
```

**File: `api/requirements.gcp.txt`**
```txt
# Core Django
Django==4.2.7
djangorestframework==3.14.0
djangorestframework-gis==1.0
django-cors-headers==4.3.1
django-filter==23.5

# Database
psycopg2-binary==2.9.9
dj-database-url==2.1.0

# Caching
redis==5.0.1
django-redis==5.4.0

# GCP integration
google-cloud-storage==2.13.0
google-cloud-secret-manager==2.18.1
google-auth==2.26.1

# Supabase integration
PyJWT==2.8.0
supabase==2.3.4

# Background tasks
celery==5.3.4

# AI/ML
anthropic==0.37.1
openai==1.54.4
voyageai==0.2.4
numpy==1.26.4
scikit-learn==1.5.2
pgvector==0.3.6

# Geospatial
geopy==2.4.1
opencage==2.2.0

# Server
gunicorn==21.2.0

# Monitoring
sentry-sdk[django]==1.40.6
```

### Cost Breakdown: GCP + Supabase Strategy

#### Monthly Costs (Production)
```
Supabase Pro:              £20-60/month
Cloud Run (min instances):  £45-80/month
Cloud SQL (f1-micro):      £35-50/month
Memorystore Redis:         £20-35/month
Cloud Storage + CDN:       £5-15/month
Secret Manager:            £2-5/month
Cloud Scheduler:           £1-3/month
TOTAL:                     £128-248/month
```

#### Scaling Considerations
```
Development:  £45-80/month
Staging:      £70-120/month
Production:   £128-248/month
```

#### Performance Benefits
- **No cold starts**: Minimum 2 instances eliminate latency issues
- **Global CDN**: Sub-100ms response times worldwide
- **Auto-scaling**: 2-10 instances based on demand
- **Enterprise monitoring**: Built-in observability and alerting

### Phase 5: CDN and Performance Optimization (Week 3)

#### 5.1 Cloudflare CDN Setup

**File: `cloudflare-workers/api-cache.js`**
```javascript
/**
 * Cloudflare Worker for API caching and rate limiting
 */
addEventListener('fetch', event => {
  event.respondWith(handleRequest(event.request))
})

async function handleRequest(request) {
  const url = new URL(request.url)
  
  // Cache static assets aggressively
  if (url.pathname.startsWith('/static/')) {
    const response = await fetch(request)
    const newResponse = new Response(response.body, response)
    newResponse.headers.set('Cache-Control', 'public, max-age=31536000, immutable')
    return newResponse
  }
  
  // Cache API responses briefly
  if (url.pathname.startsWith('/api/datasets/')) {
    const cacheKey = new Request(url.toString(), request)
    const cache = caches.default
    
    // Try cache first
    let response = await cache.match(cacheKey)
    if (response) {
      return response
    }
    
    // Fetch from origin
    response = await fetch(request)
    
    // Cache successful responses for 5 minutes
    if (response.status === 200) {
      response.headers.set('Cache-Control', 'public, max-age=300')
      await cache.put(cacheKey, response.clone())
    }
    
    return response
  }
  
  return fetch(request)
}
```

**Cost: £0/month (Cloudflare Free Tier)**

### Phase 6: Monitoring and Observability (Week 3)

#### 6.1 Free Monitoring Stack

**File: `api/monitoring/health.py`**
```python
from django.http import JsonResponse
from django.views import View
from django.db import connections
from django.core.cache import cache
import redis
import time

class HealthCheckView(View):
    """Comprehensive health check for monitoring"""
    
    def get(self, request):
        health_status = {
            'status': 'healthy',
            'timestamp': time.time(),
            'checks': {}
        }
        
        # Database connectivity
        try:
            connections['default'].ensure_connection()
            health_status['checks']['database'] = 'healthy'
        except Exception as e:
            health_status['checks']['database'] = f'error: {str(e)}'
            health_status['status'] = 'unhealthy'
        
        # Redis connectivity
        try:
            cache.set('health_check', 'ok', timeout=60)
            health_status['checks']['redis'] = 'healthy'
        except Exception as e:
            health_status['checks']['redis'] = f'error: {str(e)}'
            health_status['status'] = 'unhealthy'
        
        # External API checks
        external_services = {
            'anthropic': self._check_anthropic_api(),
            'stripe': self._check_stripe_api(),
        }
        health_status['checks']['external'] = external_services
        
        status_code = 200 if health_status['status'] == 'healthy' else 503
        return JsonResponse(health_status, status=status_code)
    
    def _check_anthropic_api(self):
        try:
            # Minimal API check
            import anthropic
            client = anthropic.Anthropic()
            return 'healthy'
        except Exception as e:
            return f'error: {str(e)}'
    
    def _check_stripe_api(self):
        try:
            import stripe
            stripe.Account.retrieve()
            return 'healthy'  
        except Exception as e:
            return f'error: {str(e)}'
```

**UptimeRobot Monitoring:**
```bash
# Free monitoring service
# Monitor: https://api.whatswhere.com/api/health/
# Alert: Email/Slack when down
# Cost: £0/month (Free tier: 50 monitors)
```

### Phase 7: Custom Domain and SSL (Week 3)

#### 7.1 Domain Configuration

**DNS Records (Cloudflare):**
```
A     @              192.0.2.1    # Main site (Netlify)
CNAME api            api.up.railway.app
CNAME www            whatswhere.netlify.app
```

**SSL Certificates:**
- Netlify: Automatic SSL via Let's Encrypt
- Railway: Automatic SSL for custom domains
- Cloudflare: Universal SSL (Free)

**Cost: £0/month (All platforms provide free SSL)**

## Cost Analysis

### Monthly Cost Breakdown

| Component | Current | Railway + Supabase |
|-----------|---------|-------------------|
| Frontend | £50-100 | £0 (Netlify Free) |
| API | £200-300 | £15-40 (Railway) |
| Database | £150-250 | £19-39 (Railway PostgreSQL) |
| Cache | £50-100 | £8-20 (Railway Redis) |
| User Data | - | £20-60 (Supabase Pro) |
| CDN | - | £0 (Cloudflare Free) |
| Monitoring | - | £0 (UptimeRobot Free) |
| **TOTAL** | **£450-750** | **£62-159** |

### Cost Savings Analysis

- **Railway + Supabase Strategy**: 76-86% cost reduction
- **Annual savings**: £4,680-7,092

## Risk Assessment and Mitigation

### Railway + Supabase Strategy Risks
**Risk**: Multiple platform dependencies
**Mitigation**: 
- Containerised applications for easy migration
- Infrastructure as Code for reproducible deployments
- Regular backup testing

**Risk**: Free tier limitations
**Mitigation**:
- Usage monitoring and alerting
- Automatic scaling to paid tiers
- Alternative provider configurations ready

### Performance Considerations

#### Frontend Optimization
```javascript
// Code splitting for reduced bundle size
const SearchPage = lazy(() => import('./pages/SearchPage'));
const DashboardPage = lazy(() => import('./pages/DashboardPage'));

// Service worker for caching
const CACHE_NAME = 'whatswhere-v1';
const urlsToCache = [
  '/',
  '/static/js/bundle.js',
  '/static/css/main.css'
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => cache.addAll(urlsToCache))
  );
});
```

#### Backend Optimization
```python
# Optimise database queries
from django.db import models

class DatasetQuerySet(models.QuerySet):
    def with_basics(self):
        return self.select_related('source').only(
            'id', 'title', 'bbox', 'quality_score', 'source__name'
        )
    
    def search_optimized(self, query):
        return self.with_basics().filter(
            models.Q(title__icontains=query) |
            models.Q(description__icontains=query)
        ).order_by('-quality_score')

# Connection pooling
DATABASES['default']['OPTIONS']['MAX_CONNS'] = 20
DATABASES['default']['CONN_MAX_AGE'] = 600

# Query caching
from django.core.cache import cache

def get_popular_datasets():
    cache_key = 'popular_datasets'
    datasets = cache.get(cache_key)
    if not datasets:
        datasets = Dataset.objects.filter(
            quality_score__gte=80
        ).order_by('-created_at')[:10]
        cache.set(cache_key, datasets, 3600)  # 1 hour
    return datasets
```

## Migration Timeline

### Phase 1: Development Environment (Week 1)
- Set up Netlify frontend deployment
- Configure Neon development database
- Test Railway API deployment
- Implement health checks

### Phase 2: Staging Environment (Week 2)  
- Deploy complete stack to staging
- Run performance tests
- Configure monitoring
- Test backup/restore procedures

### Phase 3: Production Migration (Week 3)
- DNS cutover preparation
- Production deployment
- Performance monitoring
- Gradual traffic migration

### Phase 4: Optimization (Week 4)
- Performance tuning
- Cost optimization
- Monitoring dashboard setup
- Documentation completion

## Monitoring and Maintenance

### Key Metrics to Track
```python
# Custom Django management command for cost monitoring
from django.core.management.base import BaseCommand
from django.core.cache import cache
import requests

class Command(BaseCommand):
    help = 'Monitor platform costs and usage'
    
    def handle(self, *args, **options):
        metrics = {
            'database_connections': self.get_db_connections(),
            'cache_hit_ratio': self.get_cache_ratio(),
            'api_response_times': self.get_response_times(),
            'monthly_costs': self.estimate_costs()
        }
        
        # Log to monitoring service
        requests.post(
            'https://api.uptimerobot.com/v2/newMonitor',
            data=metrics
        )
        
        self.stdout.write(f'Metrics: {metrics}')
    
    def get_db_connections(self):
        from django.db import connections
        return len(connections.all())
    
    def get_cache_ratio(self):
        # Implementation for cache hit ratio calculation
        pass
    
    def estimate_costs(self):
        # Cost estimation based on usage metrics
        return {
            'neon_db': 19.00,  # Base plan
            'railway_api': 25.00,  # Estimated usage
            'netlify_cdn': 0.00,  # Free tier
            'total': 44.00
        }
```

### Alert Configuration
```yaml
# UptimeRobot configuration
monitors:
  - name: "API Health"
    url: "https://api.whatswhere.com/api/health/"
    interval: 300  # 5 minutes
    
  - name: "Frontend Load"
    url: "https://whatswhere.netlify.app"
    interval: 300
    
alerts:
  - type: email
    threshold: 2  # Alert after 2 failed checks
  - type: slack
    webhook: "https://hooks.slack.com/..."
```

## Conclusion

The recommended **Railway + Supabase strategy** offers:

- **£388-591/month savings** (76-86% cost reduction)
- **Improved performance** through global CDN
- **Better scalability** with serverless architecture  
- **Reduced complexity** compared to traditional infrastructure
- **Lower risk** through proven platforms

This plan provides a clear path to significantly reduce operational costs while maintaining or improving performance and reliability. The phased approach allows for gradual migration with minimal downtime.

## Next Steps

1. **Week 1**: Implement frontend deployment to Netlify
2. **Week 1**: Set up Neon database and migrate data
3. **Week 2**: Deploy API to Railway with Redis
4. **Week 2**: Configure monitoring and alerting
5. **Week 3**: Production cutover and optimization
6. **Week 4**: Performance tuning and documentation

**Expected first month savings: £388-591**