-- WhatsWhere Supabase Schema
-- This schema extends Supabase's built-in auth.users table with custom business logic
-- Run this in Supabase SQL Editor after project creation

-- Enable necessary extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- =====================================================================================
-- USER PROFILES TABLE
-- =====================================================================================
-- Extends auth.users with application-specific user data
CREATE TABLE public.user_profiles (
  id UUID REFERENCES auth.users ON DELETE CASCADE PRIMARY KEY,

  -- Basic profile information
  full_name TEXT,
  email TEXT UNIQUE NOT NULL,
  organisation TEXT,
  job_title TEXT,
  industry TEXT,
  company_size TEXT,

  -- API access
  api_key TEXT UNIQUE NOT NULL,

  -- Locale preferences (matching Django implementation)
  language VARCHAR(10) DEFAULT 'en',
  country VARCHAR(2), -- ISO country code
  currency VARCHAR(3) DEFAULT 'GBP', -- Changed to GBP for British English
  date_format VARCHAR(20) DEFAULT 'DD/MM/YYYY', -- British format

  -- Theme and UI preferences
  theme_preference TEXT DEFAULT 'light' CHECK (theme_preference IN ('light', 'dark', 'stealth')),

  -- Professional and workspace preferences
  default_search_radius INTEGER DEFAULT 10, -- kilometres
  preferred_data_formats JSONB DEFAULT '[]'::jsonb,
  saved_searches JSONB DEFAULT '[]'::jsonb,
  workspace_settings JSONB DEFAULT '{}'::jsonb,

  -- Account metadata
  referral_source VARCHAR(100),
  signup_ip INET,
  signup_user_agent TEXT,
  account_verified BOOLEAN DEFAULT FALSE,
  verification_method VARCHAR(50),

  -- Privacy and consent
  marketing_consent BOOLEAN DEFAULT FALSE,
  analytics_enabled BOOLEAN DEFAULT TRUE,
  performance_tracking BOOLEAN DEFAULT TRUE,

  -- Account security
  failed_login_attempts INTEGER DEFAULT 0,
  lockout_until TIMESTAMP WITH TIME ZONE,
  last_failed_login TIMESTAMP WITH TIME ZONE,
  last_failed_ip INET,

  -- GDPR and data retention
  data_retention_until TIMESTAMP WITH TIME ZONE,
  deletion_requested BOOLEAN DEFAULT FALSE,
  deletion_requested_date TIMESTAMP WITH TIME ZONE,
  deletion_scheduled_date TIMESTAMP WITH TIME ZONE,
  is_anonymised BOOLEAN DEFAULT FALSE, -- British spelling
  anonymised_date TIMESTAMP WITH TIME ZONE, -- British spelling

  -- Soft delete
  is_deleted BOOLEAN DEFAULT FALSE,
  deleted_date TIMESTAMP WITH TIME ZONE,
  deleted_reason TEXT,

  -- Metadata
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================================================
-- SUBSCRIPTION MANAGEMENT
-- =====================================================================================
-- Separate subscription tracking since we can't modify auth.users
CREATE TABLE public.subscriptions (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID REFERENCES auth.users ON DELETE CASCADE NOT NULL,

  -- Subscription details
  tier VARCHAR(20) DEFAULT 'free' CHECK (tier IN ('free', 'starter', 'pro', 'enterprise')),
  status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active', 'cancelled', 'expired', 'suspended')),

  -- Timing
  started_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  expires_at TIMESTAMP WITH TIME ZONE,
  cancelled_at TIMESTAMP WITH TIME ZONE,

  -- Usage limits
  monthly_search_limit INTEGER DEFAULT 100,
  monthly_api_limit INTEGER DEFAULT 0,

  -- External integration
  stripe_subscription_id TEXT UNIQUE,
  stripe_customer_id TEXT,

  -- Metadata
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

  -- Ensure one active subscription per user
  UNIQUE(user_id, status) DEFERRABLE INITIALLY DEFERRED
);

-- =====================================================================================
-- USAGE TRACKING
-- =====================================================================================
-- Monthly usage aggregation
CREATE TABLE public.monthly_usage (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID REFERENCES auth.users ON DELETE CASCADE NOT NULL,
  month DATE NOT NULL, -- First day of month

  -- Usage counts
  search_count INTEGER DEFAULT 0,
  api_call_count INTEGER DEFAULT 0,
  data_download_count INTEGER DEFAULT 0,
  data_download_size_mb DECIMAL DEFAULT 0,

  -- Metadata
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

  -- One record per user per month
  UNIQUE(user_id, month)
);

-- Individual API usage logs (for detailed tracking)
CREATE TABLE public.api_usage (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID REFERENCES auth.users ON DELETE CASCADE NOT NULL,

  -- Request details
  endpoint TEXT NOT NULL,
  method VARCHAR(10) NOT NULL,
  ip_address INET,
  user_agent TEXT,

  -- Response details
  status_code INTEGER,
  response_time_ms INTEGER,

  -- Usage metrics
  request_size_bytes INTEGER DEFAULT 0,
  response_size_bytes INTEGER DEFAULT 0,

  -- Metadata
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================================================
-- COMMUNICATION PREFERENCES
-- =====================================================================================
CREATE TABLE public.communication_preferences (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID REFERENCES auth.users ON DELETE CASCADE NOT NULL UNIQUE,

  -- Email preferences
  email_notifications BOOLEAN DEFAULT TRUE,
  security_alerts BOOLEAN DEFAULT TRUE,
  product_updates BOOLEAN DEFAULT FALSE,
  marketing_emails BOOLEAN DEFAULT FALSE,
  usage_reports BOOLEAN DEFAULT TRUE,

  -- Notification preferences
  browser_notifications BOOLEAN DEFAULT FALSE,
  api_limit_warnings BOOLEAN DEFAULT TRUE,

  -- Contact preferences
  preferred_contact_method VARCHAR(20) DEFAULT 'email' CHECK (preferred_contact_method IN ('email', 'none')),

  -- Metadata
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================================================
-- AUDIT AND COMPLIANCE
-- =====================================================================================
-- GDPR-compliant audit log
CREATE TABLE public.audit_log (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID REFERENCES auth.users ON DELETE SET NULL,

  -- Event details
  action VARCHAR(100) NOT NULL,
  resource VARCHAR(100),
  resource_id TEXT,

  -- Request context
  ip_address INET NOT NULL,
  user_agent TEXT,

  -- Event data
  details JSONB DEFAULT '{}'::jsonb,
  success BOOLEAN DEFAULT TRUE,

  -- Metadata
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Data export requests (GDPR Article 20)
CREATE TABLE public.data_export_requests (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID REFERENCES auth.users ON DELETE CASCADE NOT NULL,

  -- Request details
  status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'completed', 'failed')),
  export_format VARCHAR(20) DEFAULT 'json' CHECK (export_format IN ('json', 'csv', 'xml')),

  -- File details
  file_path TEXT,
  file_size_bytes INTEGER,
  expires_at TIMESTAMP WITH TIME ZONE DEFAULT (NOW() + INTERVAL '7 days'),

  -- Processing
  started_at TIMESTAMP WITH TIME ZONE,
  completed_at TIMESTAMP WITH TIME ZONE,
  error_message TEXT,

  -- Metadata
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================================================
-- ROW LEVEL SECURITY POLICIES
-- =====================================================================================

-- Enable RLS on all tables
ALTER TABLE user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE monthly_usage ENABLE ROW LEVEL SECURITY;
ALTER TABLE api_usage ENABLE ROW LEVEL SECURITY;
ALTER TABLE communication_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE data_export_requests ENABLE ROW LEVEL SECURITY;

-- User profiles: Users can only access their own profile
CREATE POLICY "Users can view own profile" ON user_profiles
  FOR SELECT USING (auth.uid() = id);

CREATE POLICY "Users can update own profile" ON user_profiles
  FOR UPDATE USING (auth.uid() = id);

-- Subscriptions: Users can only see their own subscriptions
CREATE POLICY "Users can view own subscriptions" ON subscriptions
  FOR SELECT USING (auth.uid() = user_id);

-- Monthly usage: Users can only see their own usage
CREATE POLICY "Users can view own usage" ON monthly_usage
  FOR SELECT USING (auth.uid() = user_id);

-- API usage: Users can only see their own API usage
CREATE POLICY "Users can view own API usage" ON api_usage
  FOR SELECT USING (auth.uid() = user_id);

-- Communication preferences: Users can manage their own preferences
CREATE POLICY "Users can manage own communication preferences" ON communication_preferences
  FOR ALL USING (auth.uid() = user_id);

-- Audit log: Users can view their own audit entries
CREATE POLICY "Users can view own audit log" ON audit_log
  FOR SELECT USING (auth.uid() = user_id);

-- Data export requests: Users can manage their own export requests
CREATE POLICY "Users can manage own export requests" ON data_export_requests
  FOR ALL USING (auth.uid() = user_id);

-- =====================================================================================
-- FUNCTIONS AND TRIGGERS
-- =====================================================================================

-- Function to auto-create user profile when user signs up
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS trigger AS $$
BEGIN
  INSERT INTO public.user_profiles (id, email, full_name, api_key)
  VALUES (
    NEW.id,
    NEW.email,
    COALESCE(NEW.raw_user_meta_data->>'full_name', NEW.email),
    'gis_' || substr(NEW.id::text, 1, 24)
  );

  -- Create default subscription (free tier)
  INSERT INTO public.subscriptions (user_id, tier, status, monthly_search_limit, monthly_api_limit)
  VALUES (NEW.id, 'free', 'active', 100, 0);

  -- Create default communication preferences
  INSERT INTO public.communication_preferences (user_id)
  VALUES (NEW.id);

  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Trigger to call function on user creation
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- Function to update user profile updated_at timestamp
CREATE OR REPLACE FUNCTION public.handle_updated_at()
RETURNS trigger AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Add updated_at triggers to relevant tables
CREATE TRIGGER user_profiles_updated_at
  BEFORE UPDATE ON user_profiles
  FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

CREATE TRIGGER subscriptions_updated_at
  BEFORE UPDATE ON subscriptions
  FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

CREATE TRIGGER monthly_usage_updated_at
  BEFORE UPDATE ON monthly_usage
  FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

CREATE TRIGGER communication_preferences_updated_at
  BEFORE UPDATE ON communication_preferences
  FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

CREATE TRIGGER data_export_requests_updated_at
  BEFORE UPDATE ON data_export_requests
  FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- =====================================================================================
-- HELPER FUNCTIONS
-- =====================================================================================

-- Function to get user's current subscription
CREATE OR REPLACE FUNCTION public.get_user_subscription(user_uuid UUID)
RETURNS TABLE (
  tier TEXT,
  status TEXT,
  monthly_search_limit INTEGER,
  monthly_api_limit INTEGER,
  expires_at TIMESTAMP WITH TIME ZONE
) AS $$
BEGIN
  RETURN QUERY
  SELECT s.tier, s.status, s.monthly_search_limit, s.monthly_api_limit, s.expires_at
  FROM subscriptions s
  WHERE s.user_id = user_uuid AND s.status = 'active'
  ORDER BY s.created_at DESC
  LIMIT 1;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get user's current month usage
CREATE OR REPLACE FUNCTION public.get_current_usage(user_uuid UUID)
RETURNS TABLE (
  search_count INTEGER,
  api_call_count INTEGER,
  data_download_count INTEGER,
  data_download_size_mb DECIMAL
) AS $$
DECLARE
  current_month DATE;
BEGIN
  current_month := DATE_TRUNC('month', CURRENT_DATE);

  RETURN QUERY
  SELECT COALESCE(mu.search_count, 0),
         COALESCE(mu.api_call_count, 0),
         COALESCE(mu.data_download_count, 0),
         COALESCE(mu.data_download_size_mb, 0)
  FROM monthly_usage mu
  WHERE mu.user_id = user_uuid AND mu.month = current_month;

  -- If no record exists, return zeros
  IF NOT FOUND THEN
    RETURN QUERY SELECT 0, 0, 0, 0.0;
  END IF;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =====================================================================================
-- INDEXES FOR PERFORMANCE
-- =====================================================================================

-- User profiles indexes
CREATE INDEX idx_user_profiles_email ON user_profiles(email);
CREATE INDEX idx_user_profiles_api_key ON user_profiles(api_key);
CREATE INDEX idx_user_profiles_organisation ON user_profiles(organisation);

-- Subscriptions indexes
CREATE INDEX idx_subscriptions_user_id ON subscriptions(user_id);
CREATE INDEX idx_subscriptions_status ON subscriptions(status);
CREATE INDEX idx_subscriptions_stripe_customer_id ON subscriptions(stripe_customer_id);

-- Usage tracking indexes
CREATE INDEX idx_monthly_usage_user_month ON monthly_usage(user_id, month);
CREATE INDEX idx_api_usage_user_created ON api_usage(user_id, created_at);
CREATE INDEX idx_api_usage_endpoint ON api_usage(endpoint);

-- Audit log indexes
CREATE INDEX idx_audit_log_user_action ON audit_log(user_id, action);
CREATE INDEX idx_audit_log_created_at ON audit_log(created_at);

-- Export requests indexes
CREATE INDEX idx_data_export_requests_user_status ON data_export_requests(user_id, status);
CREATE INDEX idx_data_export_requests_expires_at ON data_export_requests(expires_at);

-- =====================================================================================
-- COMMENTS FOR DOCUMENTATION
-- =====================================================================================

COMMENT ON TABLE user_profiles IS 'Extended user profiles linked to Supabase auth.users';
COMMENT ON TABLE subscriptions IS 'Subscription tiers and billing information';
COMMENT ON TABLE monthly_usage IS 'Aggregated monthly usage statistics per user';
COMMENT ON TABLE api_usage IS 'Detailed API usage logs for billing and analytics';
COMMENT ON TABLE communication_preferences IS 'User communication and notification preferences';
COMMENT ON TABLE audit_log IS 'GDPR-compliant audit trail of user actions';
COMMENT ON TABLE data_export_requests IS 'GDPR Article 20 data portability requests';

-- =====================================================================================
-- SAMPLE DATA (REMOVE IN PRODUCTION)
-- =====================================================================================

-- This section would normally be removed in production
-- It's included here for development and testing purposes

/*
-- Example of creating a test user profile (normally handled by trigger)
INSERT INTO user_profiles (id, email, full_name, api_key, organisation)
VALUES (
  '00000000-0000-0000-0000-000000000001',
  'test@example.com',
  'Test User',
  'gis_' || substr('00000000-0000-0000-0000-000000000001', 1, 24),
  'Test Organisation'
);
*/