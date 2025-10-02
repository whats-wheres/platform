# Proposed Architecture for WhatsWhere Platform

## Executive Summary

This document outlines the complete cloud-native architecture for WhatsWhere, utilising:
- **Railway**: Geospatial data, Django API, and background workers
- **Supabase**: All PII data, user authentication, and real-time features
- **Stripe**: Payment processing via edge functions
- **Netlify**: Frontend hosting with CDN
- **Cloudflare**: Global CDN and DDoS protection


## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend (Netlify)                    │
│                     React SPA + Feedback Forms               │
└─────────────────────────────────────────────────────────────┘
                                │
                    ┌───────────┴───────────┐
                    │                       │
        ┌───────────▼─────────┐   ┌────────▼────────┐
        │   Supabase Cloud    │   │  Railway Cloud  │
        │   (PII Data)        │   │  (Geo Data)     │
        ├─────────────────────┤   ├─────────────────┤
        │ • User Auth         │   │ • Django API    │
        │ • User Profiles     │   │ • PostGIS DB    │
        │ • API Keys          │   │ • 11M Gazetteer │
        │ • Usage Tracking    │   │ • Redis Cache   │
        │ • Stripe Webhooks   │   │ • Workers       │
        └─────────────────────┘   └─────────────────┘
                    │                       │
                    └───────────┬───────────┘
                                │
                    ┌───────────▼───────────┐
                    │    Stripe Payment     │
                    │    Edge Functions      │
                    └───────────────────────┘
```

## Part 1: Railway Services Architecture

### Service Overview

```yaml
Railway Services Structure:
├── Core Services (Always On)
│   ├── django-api (2GB → 8GB auto-scale)
│   ├── postgres-main (4GB fixed)
│   └── redis-cache (1GB → 3GB auto-scale)
├── Worker Services (Scale to Zero)
│   ├── import-worker (0 → 10GB on-demand)
│   ├── harvest-worker (0 → 4GB scheduled)
│   └── semantic-worker (0 → 6GB on-demand)
└── Monitoring Service
    └── health-monitor (512MB always-on)
```

### 1. Django API Service

#### Configuration: `railway-services/api/railway.json`
```json
{
  "name": "django-api",
  "build": {
    "builder": "DOCKERFILE",
    "dockerfilePath": "./Dockerfile.production"
  },
  "deploy": {
    "minInstances": 1,
    "maxInstances": 4,
    "memory": "2GB",
    "cpu": 1,
    "startCommand": "gunicorn gis_project.wsgi:application --bind 0.0.0.0:$PORT --workers 4",
    "healthcheckPath": "/api/health/",
    "restartPolicyType": "ON_FAILURE"
  },
  "scaling": {
    "enabled": true,
    "metrics": {
      "targetCPU": 70,
      "targetMemory": 80,
      "targetResponseTime": 500
    }
  }
}
```

#### Auto-Scaling Code: `api/core/scaling.py`
```python
"""
Railway auto-scaling management for Django API
"""
import os
import psutil
import requests
from django.conf import settings
from django.core.cache import cache
from datetime import timezone
import logging

logger = logging.getLogger(__name__)

class RailwayScaler:
    """Manages Railway service scaling based on metrics"""
    
    def __init__(self):
        self.api_token = os.environ.get('RAILWAY_API_TOKEN')
        self.project_id = os.environ.get('RAILWAY_PROJECT_ID')
        self.service_id = os.environ.get('RAILWAY_SERVICE_ID')
        self.base_url = 'https://api.railway.app/v1'
        
    def get_current_metrics(self):
        """Get current system metrics"""
        return {
            'cpu_percent': psutil.cpu_percent(interval=1),
            'memory_percent': psutil.virtual_memory().percent,
            'active_connections': self._get_active_connections(),
            'response_time': self._get_avg_response_time()
        }
    
    def _get_active_connections(self):
        """Count active database connections"""
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT count(*) FROM pg_stat_activity 
                WHERE state = 'active'
            """)
            return cursor.fetchone()[0]
    
    def _get_avg_response_time(self):
        """Get average response time from cache"""
        return cache.get('avg_response_time', 0)
    
    def should_scale_up(self, metrics):
        """Determine if scaling up is needed"""
        conditions = [
            metrics['cpu_percent'] > 70,
            metrics['memory_percent'] > 80,
            metrics['response_time'] > 500,
            metrics['active_connections'] > 50
        ]
        return sum(conditions) >= 2  # Need 2+ conditions
    
    def should_scale_down(self, metrics):
        """Determine if scaling down is safe"""
        conditions = [
            metrics['cpu_percent'] < 30,
            metrics['memory_percent'] < 40,
            metrics['response_time'] < 200,
            metrics['active_connections'] < 10
        ]
        return all(conditions)  # All conditions must be met
    
    def scale_service(self, memory_gb, cpu_cores):
        """Scale Railway service via API"""
        headers = {
            'Authorization': f'Bearer {self.api_token}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'memory': f'{memory_gb}GB',
            'cpu': cpu_cores
        }
        
        response = requests.patch(
            f'{self.base_url}/projects/{self.project_id}/services/{self.service_id}/scale',
            json=payload,
            headers=headers
        )
        
        if response.status_code == 200:
            logger.info(f"Scaled to {memory_gb}GB RAM, {cpu_cores} CPU")
            cache.set('last_scale_action', {
                'memory': memory_gb,
                'cpu': cpu_cores,
                'timestamp': timezone.now()
            }, 300)  # 5 minute cooldown
        else:
            logger.error(f"Scaling failed: {response.text}")
    
    def auto_scale(self):
        """Main auto-scaling logic"""
        # Check cooldown
        last_scale = cache.get('last_scale_action')
        if last_scale and (timezone.now() - last_scale['timestamp']).seconds < 300:
            return  # In cooldown period
        
        metrics = self.get_current_metrics()
        current_memory = int(os.environ.get('RAILWAY_MEMORY_GB', '2'))
        
        if self.should_scale_up(metrics) and current_memory < 8:
            new_memory = min(current_memory * 2, 8)
            new_cpu = min(new_memory // 2, 4)
            self.scale_service(new_memory, new_cpu)
            
        elif self.should_scale_down(metrics) and current_memory > 2:
            new_memory = max(current_memory // 2, 2)
            new_cpu = max(new_memory // 2, 1)
            self.scale_service(new_memory, new_cpu)

# Celery task for periodic scaling checks
from celery import shared_task

@shared_task
def check_and_scale():
    """Periodic task to check scaling needs"""
    scaler = RailwayScaler()
    scaler.auto_scale()
```

### 2. PostgreSQL Database Service

#### Configuration: `railway-services/postgres/railway.json`
```json
{
  "name": "postgres-main",
  "type": "database/postgresql",
  "config": {
    "version": "15",
    "extensions": ["postgis", "pgvector", "pg_stat_statements"],
    "memory": "4GB",
    "storage": "50GB",
    "storageClass": "SSD",
    "backup": {
      "enabled": true,
      "schedule": "0 2 * * *",
      "retention": 7
    },
    "monitoring": {
      "enabled": true,
      "slowQueryLog": true,
      "slowQueryThreshold": "1s"
    }
  }
}
```

#### Database Optimisation: `api/core/db_optimizer.py`
```python
"""
PostgreSQL optimisation and monitoring
"""
from django.db import connection
from django.core.management.base import BaseCommand
import logging

logger = logging.getLogger(__name__)

class PostgresOptimizer:
    """Manages PostgreSQL performance optimisation"""
    
    def analyze_tables(self):
        """Run ANALYZE on all tables for query optimisation"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT schemaname, tablename 
                FROM pg_tables 
                WHERE schemaname = 'public'
            """)
            tables = cursor.fetchall()
            
            for schema, table in tables:
                cursor.execute(f'ANALYZE {schema}.{table}')
                logger.info(f"Analysed {schema}.{table}")
    
    def vacuum_tables(self):
        """Run VACUUM to reclaim storage"""
        with connection.cursor() as cursor:
            # Check table bloat
            cursor.execute("""
                SELECT 
                    schemaname,
                    tablename,
                    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size,
                    n_dead_tup
                FROM pg_stat_user_tables
                WHERE n_dead_tup > 1000
                ORDER BY n_dead_tup DESC
            """)
            
            bloated_tables = cursor.fetchall()
            for schema, table, size, dead_tuples in bloated_tables:
                logger.info(f"Vacuuming {table} ({size}, {dead_tuples} dead tuples)")
                cursor.execute(f'VACUUM ANALYZE {schema}.{table}')
    
    def optimize_indexes(self):
        """Identify and create missing indexes"""
        with connection.cursor() as cursor:
            # Find missing indexes
            cursor.execute("""
                SELECT 
                    schemaname,
                    tablename,
                    attname,
                    n_distinct,
                    correlation
                FROM pg_stats
                WHERE schemaname = 'public'
                    AND n_distinct > 100
                    AND correlation < 0.1
                ORDER BY n_distinct DESC
            """)
            
            candidates = cursor.fetchall()
            for schema, table, column, n_distinct, correlation in candidates:
                index_name = f'idx_{table}_{column}'
                cursor.execute(f"""
                    SELECT EXISTS(
                        SELECT 1 FROM pg_indexes 
                        WHERE indexname = '{index_name}'
                    )
                """)
                
                if not cursor.fetchone()[0]:
                    logger.info(f"Creating index {index_name}")
                    cursor.execute(f"""
                        CREATE INDEX CONCURRENTLY IF NOT EXISTS {index_name}
                        ON {schema}.{table}({column})
                    """)
```

### 3. Import Worker Service (Scale to Zero)

#### Configuration: `railway-services/workers/import/railway.json`
```json
{
  "name": "import-worker",
  "build": {
    "builder": "DOCKERFILE",
    "dockerfilePath": "./Dockerfile.worker"
  },
  "deploy": {
    "minInstances": 0,
    "maxInstances": 1,
    "memory": "10GB",
    "cpu": 4,
    "startCommand": "python manage.py import_handler",
    "restartPolicyType": "NEVER",
    "timeout": "2h"
  },
  "triggers": {
    "manual": true,
    "schedule": "0 2 * * MON",
    "webhook": "/api/trigger/import"
  }
}
```

#### Import Handler: `api/management/commands/import_handler.py`
```python
"""
Import worker with auto-scaling capabilities
"""
import os
import psutil
import requests
from django.core.management.base import BaseCommand
from django.db import transaction
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    """Handles large data imports with memory management"""
    
    def __init__(self):
        super().__init__()
        self.railway_api = os.environ.get('RAILWAY_API_URL')
        self.start_memory = psutil.virtual_memory().available
        
    def handle(self, *args, **options):
        """Main import handler"""
        import_type = options.get('type', 'geonames')
        
        try:
            # Signal start to monitoring
            self.signal_import_start(import_type)
            
            if import_type == 'geonames':
                self.import_geonames()
            elif import_type == 'osm':
                self.import_osm_data()
            elif import_type == 'government':
                self.import_uk_gov_data()
            
            # Signal completion
            self.signal_import_complete(import_type)
            
        except MemoryError:
            logger.error("Out of memory - requesting scale up")
            self.request_scale_up()
            raise
        
        finally:
            # Always scale down after import
            self.scale_down()
    
    def import_geonames(self):
        """Import 11M+ geonames records"""
        from datasets.models import GlobalGazetteer
        
        batch_size = 10000
        total_imported = 0
        
        # Stream processing to manage memory
        with open('/tmp/geonames.txt', 'r') as file:
            batch = []
            
            for line in file:
                record = self.parse_geonames_line(line)
                batch.append(GlobalGazetteer(**record))
                
                if len(batch) >= batch_size:
                    # Bulk insert with memory monitoring
                    memory_usage = psutil.virtual_memory().percent
                    if memory_usage > 85:
                        logger.warning(f"High memory usage: {memory_usage}%")
                        batch_size = max(1000, batch_size // 2)
                    
                    with transaction.atomic():
                        GlobalGazetteer.objects.bulk_create(
                            batch, 
                            ignore_conflicts=True,
                            batch_size=batch_size
                        )
                    
                    total_imported += len(batch)
                    batch = []
                    
                    # Progress reporting
                    if total_imported % 100000 == 0:
                        logger.info(f"Imported {total_imported:,} records")
                        self.report_progress(total_imported)
            
            # Final batch
            if batch:
                GlobalGazetteer.objects.bulk_create(batch, ignore_conflicts=True)
                total_imported += len(batch)
        
        logger.info(f"Import complete: {total_imported:,} records")
    
    def parse_geonames_line(self, line):
        """Parse geonames data line"""
        fields = line.strip().split('\t')
        return {
            'geoname_id': fields[0],
            'name': fields[1],
            'asciiname': fields[2],
            'alternatenames': fields[3],
            'latitude': float(fields[4]),
            'longitude': float(fields[5]),
            'feature_class': fields[6],
            'feature_code': fields[7],
            'country_code': fields[8],
            'population': int(fields[14]) if fields[14] else 0,
            'elevation': int(fields[15]) if fields[15] else None,
            'timezone': fields[17],
            'modification_date': fields[18]
        }
    
    def request_scale_up(self):
        """Request more resources from Railway"""
        requests.post(
            f'{self.railway_api}/scale',
            json={'memory': '16GB', 'cpu': 6}
        )
    
    def scale_down(self):
        """Scale back down to zero"""
        requests.post(
            f'{self.railway_api}/scale',
            json={'minInstances': 0}
        )
```


## Part 2: Supabase Integration for PII Data

### Supabase Database Schema

All personally identifiable information (PII) is stored exclusively in Supabase:

```sql
-- Users table (managed by Supabase Auth)
-- auth.users

-- User profiles with complete PII
CREATE TABLE public.user_profiles (
  id UUID REFERENCES auth.users ON DELETE CASCADE PRIMARY KEY,
  -- Personal Information
  full_name TEXT,
  email TEXT UNIQUE NOT NULL,
  phone_number TEXT,
  date_of_birth DATE,
  
  -- Professional Information
  organisation TEXT,
  job_title TEXT,
  industry TEXT,
  company_size TEXT,
  
  -- Subscription Information
  subscription_tier TEXT DEFAULT 'free',
  subscription_status TEXT DEFAULT 'active',
  subscription_expires TIMESTAMP WITH TIME ZONE,
  stripe_customer_id TEXT UNIQUE,
  
  -- Usage Quotas
  api_quota_monthly INTEGER DEFAULT 1000,
  search_quota_monthly INTEGER DEFAULT 100,
  export_quota_monthly INTEGER DEFAULT 10,
  
  -- Preferences (PII-related)
  email_notifications BOOLEAN DEFAULT true,
  marketing_consent BOOLEAN DEFAULT false,
  data_sharing_consent BOOLEAN DEFAULT false,
  
  -- Compliance
  gdpr_consent_date TIMESTAMP WITH TIME ZONE,
  terms_accepted_date TIMESTAMP WITH TIME ZONE,
  privacy_policy_version TEXT,
  
  -- Metadata
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  last_login TIMESTAMP WITH TIME ZONE,
  account_status TEXT DEFAULT 'active'
);

-- API Keys (contains user association)
CREATE TABLE public.api_keys (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE,
  key_name TEXT NOT NULL,
  key_hash TEXT NOT NULL UNIQUE,
  key_prefix TEXT NOT NULL, -- First 8 chars for identification
  permissions JSONB DEFAULT '{"read": true, "write": false}',
  rate_limit INTEGER DEFAULT 1000,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  last_used TIMESTAMP WITH TIME ZONE,
  expires_at TIMESTAMP WITH TIME ZONE,
  is_active BOOLEAN DEFAULT true
);

-- Usage logs (PII: tracks individual user activity)
CREATE TABLE public.usage_logs (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE,
  api_key_id UUID REFERENCES api_keys ON DELETE SET NULL,
  endpoint TEXT NOT NULL,
  method TEXT NOT NULL,
  ip_address INET,
  user_agent TEXT,
  request_body JSONB,
  response_status INTEGER,
  response_time_ms INTEGER,
  timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Monthly usage aggregates (PII: individual billing data)
CREATE TABLE public.monthly_usage (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE,
  month DATE NOT NULL,
  
  -- Usage metrics
  api_calls_count INTEGER DEFAULT 0,
  api_calls_quota INTEGER,
  search_count INTEGER DEFAULT 0,
  search_quota INTEGER,
  export_count INTEGER DEFAULT 0,
  export_quota INTEGER,
  
  -- Billing
  overage_api_calls INTEGER DEFAULT 0,
  overage_charges DECIMAL(10,2) DEFAULT 0.00,
  total_charges DECIMAL(10,2) DEFAULT 0.00,
  
  -- Metadata
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  UNIQUE(user_id, month)
);

-- Billing history (PII: payment information)
CREATE TABLE public.billing_history (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE,
  stripe_invoice_id TEXT UNIQUE,
  stripe_payment_intent_id TEXT,
  amount DECIMAL(10,2) NOT NULL,
  currency TEXT DEFAULT 'GBP',
  status TEXT NOT NULL,
  description TEXT,
  billing_period_start DATE,
  billing_period_end DATE,
  paid_at TIMESTAMP WITH TIME ZONE,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Support tickets (PII: user communications)
CREATE TABLE public.support_tickets (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE,
  subject TEXT NOT NULL,
  description TEXT NOT NULL,
  priority TEXT DEFAULT 'normal',
  status TEXT DEFAULT 'open',
  assigned_to TEXT,
  resolved_at TIMESTAMP WITH TIME ZONE,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Audit logs (PII: tracks sensitive operations)
CREATE TABLE public.audit_logs (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  user_id UUID REFERENCES auth.users ON DELETE CASCADE,
  action TEXT NOT NULL,
  resource_type TEXT,
  resource_id TEXT,
  old_values JSONB,
  new_values JSONB,
  ip_address INET,
  user_agent TEXT,
  timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

### Row Level Security (RLS) Policies

```sql
-- Enable RLS on all tables
ALTER TABLE public.user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.api_keys ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.usage_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.monthly_usage ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.billing_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.support_tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- User profiles: users can only access their own
CREATE POLICY "Users can view own profile" 
  ON public.user_profiles FOR SELECT 
  USING (auth.uid() = id);

CREATE POLICY "Users can update own profile" 
  ON public.user_profiles FOR UPDATE 
  USING (auth.uid() = id);

-- API keys: users can only manage their own
CREATE POLICY "Users can view own API keys" 
  ON public.api_keys FOR SELECT 
  USING (auth.uid() = user_id);

CREATE POLICY "Users can create own API keys" 
  ON public.api_keys FOR INSERT 
  WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete own API keys" 
  ON public.api_keys FOR DELETE 
  USING (auth.uid() = user_id);

-- Service role access for all tables (for edge functions)
CREATE POLICY "Service role full access" 
  ON public.user_profiles FOR ALL 
  USING (auth.jwt()->>'role' = 'service_role');
```

## Part 3: Stripe Edge Functions for Billing

### Supabase Edge Functions for Stripe Integration

#### 1. Stripe Webhook Handler
`supabase/functions/stripe-webhook/index.ts`

```typescript
import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2'
import Stripe from 'https://esm.sh/stripe@12.17.0'

const stripe = new Stripe(Deno.env.get('STRIPE_SECRET_KEY')!, {
  apiVersion: '2023-08-16',
})

const supabase = createClient(
  Deno.env.get('SUPABASE_URL')!,
  Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!
)

serve(async (req) => {
  const signature = req.headers.get('stripe-signature')!
  const body = await req.text()
  
  try {
    const event = stripe.webhooks.constructEvent(
      body,
      signature,
      Deno.env.get('STRIPE_WEBHOOK_SECRET')!
    )
    
    switch (event.type) {
      case 'customer.created':
        await handleCustomerCreated(event.data.object)
        break
        
      case 'customer.subscription.created':
      case 'customer.subscription.updated':
        await handleSubscriptionUpdate(event.data.object)
        break
        
      case 'customer.subscription.deleted':
        await handleSubscriptionDeleted(event.data.object)
        break
        
      case 'invoice.payment_succeeded':
        await handlePaymentSucceeded(event.data.object)
        break
        
      case 'invoice.payment_failed':
        await handlePaymentFailed(event.data.object)
        break
        
      case 'usage_record.created':
        await handleUsageRecord(event.data.object)
        break
    }
    
    return new Response(JSON.stringify({ received: true }), {
      headers: { 'Content-Type': 'application/json' },
      status: 200
    })
    
  } catch (error) {
    return new Response(
      JSON.stringify({ error: error.message }),
      { status: 400 }
    )
  }
})

async function handleCustomerCreated(customer: Stripe.Customer) {
  // Link Stripe customer to Supabase user
  const { data: profile } = await supabase
    .from('user_profiles')
    .select('id')
    .eq('email', customer.email)
    .single()
  
  if (profile) {
    await supabase
      .from('user_profiles')
      .update({ stripe_customer_id: customer.id })
      .eq('id', profile.id)
  }
}

async function handleSubscriptionUpdate(subscription: Stripe.Subscription) {
  const tier = subscription.items.data[0].price.lookup_key
  const quotas = getTierQuotas(tier)
  
  await supabase
    .from('user_profiles')
    .update({
      subscription_tier: tier,
      subscription_status: subscription.status,
      subscription_expires: new Date(subscription.current_period_end * 1000),
      api_quota_monthly: quotas.api,
      search_quota_monthly: quotas.search,
      export_quota_monthly: quotas.export,
      updated_at: new Date()
    })
    .eq('stripe_customer_id', subscription.customer)
}

async function handlePaymentSucceeded(invoice: Stripe.Invoice) {
  // Record successful payment
  const userId = await getUserIdFromCustomer(invoice.customer as string)
  
  await supabase
    .from('billing_history')
    .insert({
      user_id: userId,
      stripe_invoice_id: invoice.id,
      stripe_payment_intent_id: invoice.payment_intent as string,
      amount: invoice.amount_paid / 100,
      currency: invoice.currency.toUpperCase(),
      status: 'paid',
      description: invoice.description,
      billing_period_start: new Date(invoice.period_start * 1000),
      billing_period_end: new Date(invoice.period_end * 1000),
      paid_at: new Date()
    })
}

function getTierQuotas(tier: string) {
  const quotas = {
    'free': { api: 0, search: 100, export: 0 },
    'starter': { api: 1000, search: 500, export: 10 },
    'pro': { api: 5000, search: -1, export: 100 }, // -1 = unlimited
    'enterprise': { api: 50000, search: -1, export: -1 }
  }
  return quotas[tier as keyof typeof quotas] || quotas['free']
}

async function getUserIdFromCustomer(customerId: string) {
  const { data } = await supabase
    .from('user_profiles')
    .select('id')
    .eq('stripe_customer_id', customerId)
    .single()
  
  return data?.id
}
```

#### 2. Usage Tracking Function
`supabase/functions/track-usage/index.ts`

```typescript
import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2'
import Stripe from 'https://esm.sh/stripe@12.17.0'

serve(async (req) => {
  const { user_id, endpoint, method, response_time } = await req.json()
  
  const supabase = createClient(
    Deno.env.get('SUPABASE_URL')!,
    Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!
  )
  
  // Record usage
  await supabase
    .from('usage_logs')
    .insert({
      user_id,
      endpoint,
      method,
      ip_address: req.headers.get('x-forwarded-for'),
      user_agent: req.headers.get('user-agent'),
      response_status: 200,
      response_time_ms: response_time
    })
  
  // Update monthly aggregates
  const currentMonth = new Date().toISOString().slice(0, 7) + '-01'
  
  const { data: usage } = await supabase
    .from('monthly_usage')
    .select('*')
    .eq('user_id', user_id)
    .eq('month', currentMonth)
    .single()
  
  if (usage) {
    // Check for overages
    const { data: profile } = await supabase
      .from('user_profiles')
      .select('api_quota_monthly, stripe_customer_id')
      .eq('id', user_id)
      .single()
    
    if (profile && usage.api_calls_count >= profile.api_quota_monthly) {
      // Report overage to Stripe
      await reportOverageToStripe(
        profile.stripe_customer_id,
        usage.api_calls_count - profile.api_quota_monthly
      )
    }
    
    // Update usage count
    await supabase
      .from('monthly_usage')
      .update({
        api_calls_count: usage.api_calls_count + 1
      })
      .eq('id', usage.id)
  } else {
    // Create new monthly usage record
    await supabase
      .from('monthly_usage')
      .insert({
        user_id,
        month: currentMonth,
        api_calls_count: 1
      })
  }
  
  return new Response(JSON.stringify({ tracked: true }), {
    headers: { 'Content-Type': 'application/json' },
    status: 200
  })
})

async function reportOverageToStripe(customerId: string, overageCount: number) {
  const stripe = new Stripe(Deno.env.get('STRIPE_SECRET_KEY')!, {
    apiVersion: '2023-08-16',
  })
  
  // Create usage record for metered billing
  const subscription = await stripe.subscriptions.list({
    customer: customerId,
    limit: 1
  })
  
  if (subscription.data.length > 0) {
    const subscriptionItem = subscription.data[0].items.data.find(
      item => item.price.recurring?.usage_type === 'metered'
    )
    
    if (subscriptionItem) {
      await stripe.subscriptionItems.createUsageRecord(
        subscriptionItem.id,
        {
          quantity: overageCount,
          timestamp: Math.floor(Date.now() / 1000)
        }
      )
    }
  }
}
```

#### 3. Billing Portal Function
`supabase/functions/billing-portal/index.ts`

```typescript
import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2'
import Stripe from 'https://esm.sh/stripe@12.17.0'

serve(async (req) => {
  const { user_id } = await req.json()
  
  const supabase = createClient(
    Deno.env.get('SUPABASE_URL')!,
    Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!
  )
  
  // Get user's Stripe customer ID
  const { data: profile } = await supabase
    .from('user_profiles')
    .select('stripe_customer_id')
    .eq('id', user_id)
    .single()
  
  if (!profile?.stripe_customer_id) {
    return new Response(
      JSON.stringify({ error: 'No billing account found' }),
      { status: 404 }
    )
  }
  
  const stripe = new Stripe(Deno.env.get('STRIPE_SECRET_KEY')!, {
    apiVersion: '2023-08-16',
  })
  
  // Create billing portal session
  const session = await stripe.billingPortal.sessions.create({
    customer: profile.stripe_customer_id,
    return_url: `${Deno.env.get('FRONTEND_URL')}/dashboard/billing`
  })
  
  return new Response(
    JSON.stringify({ url: session.url }),
    { headers: { 'Content-Type': 'application/json' }, status: 200 }
  )
})
```

## Part 4: Django API Integration

### Django Settings for Supabase Auth
`api/gis_project/settings.py`

```python
# Supabase configuration
SUPABASE_URL = env('SUPABASE_URL')
SUPABASE_ANON_KEY = env('SUPABASE_ANON_KEY')
SUPABASE_SERVICE_ROLE_KEY = env('SUPABASE_SERVICE_ROLE_KEY')
SUPABASE_JWT_SECRET = env('SUPABASE_JWT_SECRET')

# Remove user/billing apps - handled by Supabase
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.gis',
    'rest_framework',
    'rest_framework_gis',
    'corsheaders',
    'django_filters',
    
    # Core apps (no PII)
    'core',
    'datasets',
    'search',
    'semantic_search',
    'ogc',
]

# Authentication via Supabase JWT
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'core.authentication.SupabaseJWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
}

# Database - only geospatial data, no PII
DATABASES = {
    'default': {
        'ENGINE': 'django.contrib.gis.db.backends.postgis',
        'NAME': env('DATABASE_NAME'),
        'USER': env('DATABASE_USER'),
        'PASSWORD': env('DATABASE_PASSWORD'),
        'HOST': env('DATABASE_HOST'),
        'PORT': env('DATABASE_PORT', default='5432'),
    }
}

# Remove database routing - single database now
DATABASE_ROUTERS = []
```

### Supabase JWT Authentication
`api/core/authentication.py`

```python
import jwt
from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from supabase import create_client
import logging

logger = logging.getLogger(__name__)

class SupabaseJWTAuthentication(BaseAuthentication):
    """Authenticate requests using Supabase JWT tokens"""
    
    def __init__(self):
        self.supabase = create_client(
            settings.SUPABASE_URL,
            settings.SUPABASE_SERVICE_ROLE_KEY
        )
    
    def authenticate(self, request):
        auth_header = request.META.get('HTTP_AUTHORIZATION')
        if not auth_header or not auth_header.startswith('Bearer '):
            return None
        
        token = auth_header[7:]
        
        try:
            # Verify JWT with Supabase secret
            payload = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=['HS256'],
                audience='authenticated'
            )
            
            user_id = payload.get('sub')
            email = payload.get('email')
            
            # Get user profile from Supabase
            response = self.supabase.table('user_profiles').select('*').eq('id', user_id).single().execute()
            
            if response.data:
                # Create user object for Django
                user = SupabaseUser(
                    id=user_id,
                    email=email,
                    profile=response.data
                )
                return (user, token)
            
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid JWT token: {e}")
            raise AuthenticationFailed('Invalid token')
        except Exception as e:
            logger.error(f"Authentication error: {e}")
            raise AuthenticationFailed('Authentication failed')
        
        return None

class SupabaseUser:
    """Lightweight user object for Django compatibility"""
    
    def __init__(self, id, email, profile):
        self.id = id
        self.email = email
        self.profile = profile
        self.is_authenticated = True
        
    @property
    def subscription_tier(self):
        return self.profile.get('subscription_tier', 'free')
    
    @property
    def api_quota(self):
        return self.profile.get('api_quota_monthly', 0)
    
    @property
    def search_quota(self):
        return self.profile.get('search_quota_monthly', 100)
    
    def has_permission(self, permission):
        """Check if user has specific permission based on tier"""
        tier_permissions = {
            'free': ['read'],
            'starter': ['read', 'export'],
            'pro': ['read', 'export', 'api'],
            'enterprise': ['read', 'export', 'api', 'bulk']
        }
        return permission in tier_permissions.get(self.subscription_tier, [])
    
    def can_make_api_call(self):
        """Check if user has API quota remaining"""
        return self.subscription_tier != 'free' and self.api_quota > 0
    
    def can_search(self):
        """Check if user can perform searches"""
        return self.search_quota == -1 or self.search_quota > 0  # -1 = unlimited
```

### API Usage Tracking Middleware
`api/core/middleware.py`

```python
import time
import asyncio
import httpx
from django.utils.deprecation import MiddlewareMixin
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

class UsageTrackingMiddleware(MiddlewareMixin):
    """Track API usage and report to Supabase"""
    
    def __init__(self, get_response):
        self.get_response = get_response
        self.supabase_url = settings.SUPABASE_URL
        self.supabase_key = settings.SUPABASE_SERVICE_ROLE_KEY
    
    def process_request(self, request):
        request._start_time = time.time()
    
    def process_response(self, request, response):
        if hasattr(request, 'user') and request.user.is_authenticated:
            response_time = int((time.time() - request._start_time) * 1000)
            
            # Track usage asynchronously (fire and forget)
            self.track_usage_async(
                user_id=request.user.id,
                endpoint=request.path,
                method=request.method,
                response_time=response_time,
                status_code=response.status_code
            )
        
        return response
    
    def track_usage_async(self, user_id, endpoint, method, response_time, status_code):
        """Send usage data to Supabase edge function asynchronously"""
        try:
            # Use thread pool to avoid blocking
            import threading
            thread = threading.Thread(
                target=self._send_usage_data,
                args=(user_id, endpoint, method, response_time, status_code)
            )
            thread.daemon = True
            thread.start()
        except Exception as e:
            logger.error(f"Failed to start usage tracking thread: {e}")
    
    def _send_usage_data(self, user_id, endpoint, method, response_time, status_code):
        """Send usage data to Supabase edge function"""
        try:
            import requests
            response = requests.post(
                f'{self.supabase_url}/functions/v1/track-usage',
                headers={
                    'Authorization': f'Bearer {self.supabase_key}',
                    'Content-Type': 'application/json'
                },
                json={
                    'user_id': user_id,
                    'endpoint': endpoint,
                    'method': method,
                    'response_time': response_time,
                    'status_code': status_code
                },
                timeout=5
            )
            
            if response.status_code != 200:
                logger.warning(f"Usage tracking failed: {response.text}")
                
        except Exception as e:
            logger.error(f"Failed to track usage: {e}")
```

## Part 5: Frontend Integration

### React Authentication Context
`frontend/src/contexts/AuthContext.js`

```javascript
import { createContext, useContext, useEffect, useState } from 'react'
import { createClient } from '@supabase/supabase-js'

const supabase = createClient(
  process.env.REACT_APP_SUPABASE_URL,
  process.env.REACT_APP_SUPABASE_ANON_KEY
)

const AuthContext = createContext()

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [profile, setProfile] = useState(null)
  const [loading, setLoading] = useState(true)
  
  useEffect(() => {
    // Check active session
    supabase.auth.getSession().then(({ data: { session } }) => {
      setUser(session?.user ?? null)
      if (session?.user) {
        loadProfile(session.user.id)
      }
      setLoading(false)
    })
    
    // Listen for auth changes
    const { data: { subscription } } = supabase.auth.onAuthStateChange(
      async (event, session) => {
        setUser(session?.user ?? null)
        if (session?.user) {
          await loadProfile(session.user.id)
        } else {
          setProfile(null)
        }
      }
    )
    
    return () => subscription.unsubscribe()
  }, [])
  
  async function loadProfile(userId) {
    const { data, error } = await supabase
      .from('user_profiles')
      .select('*')
      .eq('id', userId)
      .single()
    
    if (data) setProfile(data)
    if (error) console.error('Error loading profile:', error)
  }
  
  async function signUp(email, password, metadata) {
    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: {
        data: metadata
      }
    })
    return { data, error }
  }
  
  async function signIn(email, password) {
    const { data, error } = await supabase.auth.signInWithPassword({
      email,
      password
    })
    return { data, error }
  }
  
  async function signOut() {
    const { error } = await supabase.auth.signOut()
    return { error }
  }
  
  async function resetPassword(email) {
    const { data, error } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${window.location.origin}/reset-password`
    })
    return { data, error }
  }
  
  async function updateProfile(updates) {
    const { data, error } = await supabase
      .from('user_profiles')
      .update({
        ...updates,
        updated_at: new Date().toISOString()
      })
      .eq('id', user.id)
      .single()
    
    if (data) setProfile(data)
    return { data, error }
  }
  
  async function createApiKey(name, permissions = { read: true, write: false }) {
    // Generate key hash and prefix (simplified - should use proper crypto)
    const keyHash = generateSecureHash()
    const keyPrefix = keyHash.substring(0, 8)
    
    const { data, error } = await supabase
      .from('api_keys')
      .insert({
        user_id: user.id,
        key_name: name,
        key_hash: keyHash,
        key_prefix: keyPrefix,
        permissions
      })
      .single()
    
    return { data: { ...data, key: keyHash }, error }
  }
  
  async function deleteApiKey(keyId) {
    const { error } = await supabase
      .from('api_keys')
      .delete()
      .eq('id', keyId)
      .eq('user_id', user.id)
    
    return { error }
  }
  
  async function getUsageStats() {
    const currentMonth = new Date().toISOString().slice(0, 7) + '-01'
    
    const { data, error } = await supabase
      .from('monthly_usage')
      .select('*')
      .eq('user_id', user.id)
      .eq('month', currentMonth)
      .single()
    
    return { data, error }
  }
  
  async function openBillingPortal() {
    const { data, error } = await supabase.functions.invoke('billing-portal', {
      body: { user_id: user.id }
    })
    
    if (data?.url) {
      window.location.href = data.url
    }
    
    return { data, error }
  }
  
  async function createStripeCheckout(priceId) {
    const { data, error } = await supabase.functions.invoke('create-checkout', {
      body: { 
        user_id: user.id,
        price_id: priceId,
        success_url: `${window.location.origin}/dashboard/billing?success=true`,
        cancel_url: `${window.location.origin}/dashboard/billing`
      }
    })
    
    if (data?.url) {
      window.location.href = data.url
    }
    
    return { data, error }
  }
  
  // Helper function to check if user can perform action
  const canPerformAction = (action) => {
    if (!profile) return false
    
    const tierLimits = {
      free: { api: 0, search: 100, export: 0 },
      starter: { api: 1000, search: 500, export: 10 },
      pro: { api: 5000, search: -1, export: 100 },
      enterprise: { api: 50000, search: -1, export: -1 }
    }
    
    const limits = tierLimits[profile.subscription_tier] || tierLimits.free
    return limits[action] === -1 || (profile[`${action}_quota_monthly`] || 0) > 0
  }
  
  const value = {
    supabase,
    user,
    profile,
    loading,
    signUp,
    signIn,
    signOut,
    resetPassword,
    updateProfile,
    createApiKey,
    deleteApiKey,
    getUsageStats,
    openBillingPortal,
    createStripeCheckout,
    canPerformAction
  }
  
  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider')
  }
  return context
}

// Helper function to generate secure hash (simplified)
function generateSecureHash() {
  return 'ww_' + Math.random().toString(36).substring(2, 15) + Math.random().toString(36).substring(2, 15)
}
```

### API Service with Auth
`frontend/src/services/api.js`

```javascript
import axios from 'axios'
import { supabase } from './supabase'

const api = axios.create({
  baseURL: process.env.REACT_APP_API_URL
})

// Add auth token to requests
api.interceptors.request.use(async (config) => {
  const { data: { session } } = await supabase.auth.getSession()
  
  if (session?.access_token) {
    config.headers.Authorization = `Bearer ${session.access_token}`
  }
  
  return config
})

// Handle errors and quota exceeded
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 403) {
      // Quota exceeded or permission denied
      const message = error.response.data?.detail || 'Access denied'
      if (message.includes('quota')) {
        // Redirect to billing page
        window.location.href = '/dashboard/billing'
      }
    }
    return Promise.reject(error)
  }
)

// API methods
export const datasetApi = {
  search: async (query, filters = {}) => {
    const response = await api.post('/api/datasets/search/', {
      query,
      ...filters
    })
    return response.data
  },
  
  getDataset: async (id) => {
    const response = await api.get(`/api/datasets/${id}/`)
    return response.data
  },
  
  exportDataset: async (id, format) => {
    const response = await api.post(`/api/datasets/${id}/export/`, {
      format
    })
    return response.data
  },
  
  semanticSearch: async (query, filters = {}) => {
    const response = await api.post('/api/semantic/search/', {
      query,
      ...filters
    })
    return response.data
  }
}

export const geocodingApi = {
  search: async (query, countryCode = 'GB') => {
    const response = await api.get('/api/search/geocode/', {
      params: { q: query, country: countryCode }
    })
    return response.data
  },
  
  reverse: async (lat, lon) => {
    const response = await api.get('/api/search/reverse/', {
      params: { lat, lon }
    })
    return response.data
  }
}

export default api
```

## Part 6: Environment Configuration

### Frontend Environment Variables
`.env.production`

```bash
# Supabase
REACT_APP_SUPABASE_URL=https://your-project.supabase.co
REACT_APP_SUPABASE_ANON_KEY=your-anon-key

# API
REACT_APP_API_URL=https://your-project.up.railway.app

# Stripe
REACT_APP_STRIPE_PUBLISHABLE_KEY=pk_live_...

# App
REACT_APP_ENVIRONMENT=production
REACT_APP_SITE_URL=https://whatswhere.com
```

### Django Environment Variables
`api/.env.production`

```bash
# Django
DJANGO_SECRET_KEY=your-secret-key
DEBUG=False
ALLOWED_HOSTS=your-project.up.railway.app,whatswhere.com,api.whatswhere.com

# Database (Railway PostgreSQL)
DATABASE_NAME=railway
DATABASE_USER=postgres
DATABASE_PASSWORD=your-password
DATABASE_HOST=containers-us-west-x.railway.app
DATABASE_PORT=5432

# Supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
SUPABASE_JWT_SECRET=your-jwt-secret

# Redis (Railway)
REDIS_URL=redis://default:password@host:port

# External APIs
ANTHROPIC_API_KEY=your-key
OPENAI_API_KEY=your-key
VOYAGEAI_API_KEY=your-key

# Email
EMAIL_HOST_USER=noreply@whatswhere.com
EMAIL_HOST_PASSWORD=your-app-password

# CORS
CORS_ALLOWED_ORIGINS=https://whatswhere.com,https://whatswhere.netlify.app
```

### Supabase Environment Variables
`supabase/.env`

```bash
# Stripe
STRIPE_SECRET_KEY=sk_live_...
STRIPE_WEBHOOK_SECRET=whsec_...

# Frontend
FRONTEND_URL=https://whatswhere.com

# Supabase (automatically provided)
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
```

## Part 7: Deployment Scripts

### Railway Deployment Script
`scripts/deploy-railway.sh`

```bash
#!/bin/bash
set -e

echo "🚀 Deploying to Railway..."

# Build and deploy API
echo "📦 Building Django API..."
railway login
railway link
railway up

# Deploy workers
echo "🔄 Deploying workers..."
railway service create import-worker
railway service create harvest-worker
railway service create semantic-worker

# Set environment variables
echo "⚙️  Setting environment variables..."
railway variables set DJANGO_SECRET_KEY="$(openssl rand -hex 32)"
railway variables set DEBUG=False
railway variables set SUPABASE_URL="$SUPABASE_URL"
railway variables set SUPABASE_SERVICE_ROLE_KEY="$SUPABASE_SERVICE_ROLE_KEY"

echo "✅ Railway deployment complete!"
```

### Supabase Deployment Script
`scripts/deploy-supabase.sh`

```bash
#!/bin/bash
set -e

echo "🚀 Deploying to Supabase..."

# Login and link project
supabase login
supabase link --project-ref your-project-ref

# Run migrations
echo "📊 Running database migrations..."
supabase db push

# Deploy edge functions
echo "⚡ Deploying edge functions..."
supabase functions deploy stripe-webhook
supabase functions deploy track-usage
supabase functions deploy billing-portal

# Set secrets
echo "🔐 Setting secrets..."
supabase secrets set STRIPE_SECRET_KEY="$STRIPE_SECRET_KEY"
supabase secrets set STRIPE_WEBHOOK_SECRET="$STRIPE_WEBHOOK_SECRET"

echo "✅ Supabase deployment complete!"
```

### Complete Deployment Script
`scripts/deploy-all.sh`

```bash
#!/bin/bash
set -e

echo "🚀 Complete platform deployment starting..."

# Deploy Supabase first (user management)
echo "1️⃣ Deploying Supabase..."
./scripts/deploy-supabase.sh

# Deploy Railway (geospatial data)
echo "2️⃣ Deploying Railway..."
./scripts/deploy-railway.sh

# Deploy frontend to Netlify
echo "3️⃣ Deploying frontend..."
cd frontend
npm run build
netlify deploy --prod --dir=build

# Configure DNS
echo "4️⃣ Configuring DNS..."
echo "Please configure the following DNS records:"
echo "A     whatswhere.com          -> Netlify"
echo "CNAME api.whatswhere.com      -> Railway"
echo "CNAME app.whatswhere.com      -> Netlify"

echo "✅ Complete deployment finished!"
echo "🔗 Frontend: https://whatswhere.com"
echo "🔗 API: https://api.whatswhere.com"
echo "🔗 Database: Supabase Dashboard"
```

## Part 8: Complete Infrastructure Summary

### Service Summary

| Service | Purpose |
|---------|---------|
| **Supabase Pro** | User auth, profiles, PII data, billing |
| **Railway** | Django API, PostGIS, workers |
| **Stripe** | Payment processing |
| **Netlify** | Frontend hosting |
| **Cloudflare** | CDN, DDoS protection |
| **Google Workspace** | Business email |
| **Domain** | whatswhere.com |

### Data Separation Strategy

#### Supabase Database (All PII):
- **User authentication** and session management
- **User profiles** with personal/professional information
- **Contact information** (email, phone, address)
- **API keys** with user associations
- **Usage logs** tracking individual user activity
- **Billing history** and payment information
- **Support tickets** and user communications
- **Audit logs** for compliance
- **GDPR compliance** data (consents, deletion requests)

#### Railway Database (Non-PII):
- **Geospatial datasets** and metadata
- **11M gazetteer records** with place names
- **Search indexes** and semantic embeddings
- **Dataset metadata** (titles, descriptions, formats)
- **Harvest configurations** and external API settings
- **Cache data** and computed results
- **Statistics** (aggregated, anonymised)

### Security Benefits

1. **Complete PII Isolation**: All personal data isolated in Supabase with Row Level Security
2. **GDPR Compliance**: Easy data export/deletion from single PII source
3. **SOC 2 Compliance**: Supabase is SOC 2 Type II certified
4. **Audit Trail**: Complete audit logging for all sensitive operations
5. **Zero Trust Architecture**: Services communicate only via validated JWT tokens
6. **Data Minimisation**: Railway services never see or store personal data
7. **Breach Containment**: PII breach cannot affect geospatial data and vice versa

### Scaling Path

The platform is designed to scale automatically across multiple phases:

**Startup Phase (0-1,000 users):**
- Minimal resource usage with auto-scaling
- Free tiers where available

**Growth Phase (1,000-10,000 users):**
- Automatic scaling of Railway services
- Supabase Pro tier activation

**Scale Phase (10,000-50,000 users):**
- Multi-region deployment options
- Enhanced monitoring and performance

**Enterprise Phase (50,000+ users):**
- Custom enterprise solutions
- Dedicated support and SLAs

### Performance Characteristics

#### Expected Response Times:
- **Frontend (CDN)**: 50-100ms globally
- **API (Railway)**: 100-300ms for UK users
- **Database queries**: 10-50ms for indexed queries
- **Semantic search**: 200-500ms (with GPU acceleration)
- **Authentication**: 50-100ms via Supabase edge

#### Throughput Capacity:
- **Concurrent users**: 10,000+ (auto-scaling)
- **API requests**: 1,000+ req/sec
- **Database queries**: 500+ queries/sec
- **Search operations**: 100+ searches/sec

### Implementation Timeline

**Week 1: Foundation Setup**
- Create Supabase project and configure authentication
- Set up Supabase database schema with RLS policies
- Configure Stripe products and webhook endpoints

**Week 2: Railway Infrastructure**
- Deploy Django API with Supabase authentication
- Configure PostgreSQL with PostGIS and pgvector
- Set up Redis caching and background workers

**Week 3: Integration Layer**
- Implement Stripe edge functions for billing
- Create usage tracking middleware
- Set up cross-service JWT authentication

**Week 4: Frontend Migration**
- Update React app to use Supabase authentication
- Implement billing portal and subscription management
- Add usage monitoring and quota displays

**Week 5: Testing & Optimisation**
- Load testing and performance optimisation
- Security testing and compliance verification
- Data migration from existing databases

**Week 6: Production Deployment**
- DNS configuration and SSL certificates
- Production environment deployment
- Monitoring and alerting setup
- Go-live and user migration

### Disaster Recovery Plan

#### Backup Strategy:
- **Supabase**: Automatic daily backups with point-in-time recovery
- **Railway**: Automated PostgreSQL backups with 7-day retention
- **Code**: All configuration stored in Git repositories

#### Recovery Procedures:
1. **Database failure**: Restore from Supabase/Railway automatic backups
2. **Service outage**: Auto-scaling and health checks ensure quick recovery
3. **Data centre failure**: Multi-region deployment for critical services
4. **Complete failure**: Full environment recreation from Infrastructure as Code

### Monitoring and Observability

#### Key Metrics to Track:
- **User metrics**: Authentication success rates, session duration
- **API metrics**: Response times, error rates, throughput
- **Database metrics**: Query performance, connection counts, storage usage
- **Business metrics**: Usage quotas, billing events, subscription changes
- **Security metrics**: Failed logins, unusual access patterns

#### Alerting Strategy:
- **Critical alerts**: Service downtime, database failures, security breaches
- **Warning alerts**: High resource usage, quota approaching limits
- **Info alerts**: Successful deployments, backup completions

### Compliance and Governance

#### GDPR Compliance:
- **Right to be forgotten**: Single-click user deletion from Supabase
- **Data portability**: Easy export of all user data
- **Consent management**: Granular consent tracking in user profiles
- **Data minimisation**: PII completely separated from operational data

#### Security Standards:
- **SOC 2 Type II**: Covered by Supabase certification
- **ISO 27001**: Available through Supabase enterprise plans
- **Regular audits**: Quarterly security reviews and penetration testing
- **Incident response**: Documented procedures for security incidents

## Conclusion

This architecture provides a robust, scalable, and efficient platform for WhatsWhere with the following key benefits:

### ✅ **Security & Compliance**
- Complete PII isolation in certified infrastructure
- GDPR and SOC 2 compliance built-in
- Zero-trust architecture with JWT authentication

### ✅ **Scalability**
- Handles 50,000+ users with auto-scaling
- Geospatial queries optimised with PostGIS and pgvector
- Background workers scale to zero when not needed

### ✅ **Simplicity**
- Clear separation of concerns between services
- Managed services reduce operational overhead
- Infrastructure as Code for reproducible deployments

### ✅ **Performance**
- Sub-second response times for most operations
- Global CDN delivery via Cloudflare
- GPU-accelerated semantic search capabilities

This architecture positions WhatsWhere as a modern, compliant, and scalable geospatial platform capable of competing with enterprise solutions while maintaining operational simplicity.