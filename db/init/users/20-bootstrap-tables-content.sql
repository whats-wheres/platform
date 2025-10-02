-- Bootstrap tables for Users Database (Authentication, profiles, security)
-- These provide initial table structures for development

-- Core user account tables in accounts schema
CREATE TABLE IF NOT EXISTS accounts.user_profile (
    id SERIAL PRIMARY KEY,
    user_id INTEGER UNIQUE NOT NULL, -- Reference to Django auth_user
    subscription_tier VARCHAR(20) DEFAULT 'free',
    api_key VARCHAR(255),
    preferences JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS accounts.api_usage (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    endpoint VARCHAR(255) NOT NULL,
    method VARCHAR(10) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    response_status INTEGER,
    processing_time_ms INTEGER
);

CREATE TABLE IF NOT EXISTS accounts.monthly_usage (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    total_requests INTEGER DEFAULT 0,
    data_downloaded_mb DECIMAL(10, 2) DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(user_id, year, month)
);

-- Personal identifiable information in pii schema (encrypted data)
CREATE TABLE IF NOT EXISTS pii.user_personal_data (
    id SERIAL PRIMARY KEY,
    user_id INTEGER UNIQUE NOT NULL,
    encrypted_email_backup TEXT, -- Encrypted backup of email
    encrypted_phone TEXT, -- Encrypted phone number
    encrypted_address TEXT, -- Encrypted address
    data_retention_date DATE, -- For GDPR compliance
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pii.data_export_request (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    request_type VARCHAR(50) NOT NULL, -- 'export' or 'deletion'
    status VARCHAR(20) DEFAULT 'pending',
    requested_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    completed_at TIMESTAMP WITH TIME ZONE,
    export_file_path VARCHAR(500)
);

-- Security-related data in security schema
CREATE TABLE IF NOT EXISTS security.user_session (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    session_key VARCHAR(255) NOT NULL,
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    is_active BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS security.mfa_configuration (
    id SERIAL PRIMARY KEY,
    user_id INTEGER UNIQUE NOT NULL,
    is_enabled BOOLEAN DEFAULT FALSE,
    secret_key TEXT, -- TOTP secret (encrypted)
    backup_codes TEXT[], -- Encrypted backup codes
    last_used_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS security.trusted_device (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    device_fingerprint VARCHAR(255) NOT NULL,
    device_name VARCHAR(255),
    trusted_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE,
    is_active BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS security.audit_log (
    id SERIAL PRIMARY KEY,
    user_id INTEGER,
    action VARCHAR(100) NOT NULL,
    resource VARCHAR(255),
    ip_address INET,
    user_agent TEXT,
    additional_data JSONB,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS security.password_history (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    password_hash VARCHAR(255) NOT NULL, -- Old password hash for reuse prevention
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for performance and security
CREATE INDEX IF NOT EXISTS idx_user_profile_user_id ON accounts.user_profile(user_id);
CREATE INDEX IF NOT EXISTS idx_user_profile_tier ON accounts.user_profile(subscription_tier);
CREATE INDEX IF NOT EXISTS idx_api_usage_user_timestamp ON accounts.api_usage(user_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_monthly_usage_user ON accounts.monthly_usage(user_id, year, month);

CREATE INDEX IF NOT EXISTS idx_personal_data_user_id ON pii.user_personal_data(user_id);
CREATE INDEX IF NOT EXISTS idx_export_request_user ON pii.data_export_request(user_id, status);

CREATE INDEX IF NOT EXISTS idx_session_user_active ON security.user_session(user_id, is_active);
CREATE INDEX IF NOT EXISTS idx_session_expires ON security.user_session(expires_at);
CREATE INDEX IF NOT EXISTS idx_mfa_user_id ON security.mfa_configuration(user_id);
CREATE INDEX IF NOT EXISTS idx_trusted_device_user ON security.trusted_device(user_id, is_active);
CREATE INDEX IF NOT EXISTS idx_audit_log_user_timestamp ON security.audit_log(user_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_log_action ON security.audit_log(action, timestamp);
CREATE INDEX IF NOT EXISTS idx_password_history_user ON security.password_history(user_id, created_at);

-- Log successful initialization
SELECT 'Users database bootstrap tables created successfully' AS bootstrap_status;