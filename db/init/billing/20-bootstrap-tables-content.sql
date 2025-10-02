-- Bootstrap tables for Billing Database (Subscriptions, payments, financial data)
-- These provide initial table structures for development with PCI-DSS considerations

-- Stripe product and pricing information
CREATE TABLE IF NOT EXISTS public.billing_stripe_product (
    id SERIAL PRIMARY KEY,
    stripe_product_id VARCHAR(100) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    tier VARCHAR(20) NOT NULL, -- 'free', 'starter', 'pro', 'enterprise'
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.billing_stripe_price (
    id SERIAL PRIMARY KEY,
    stripe_price_id VARCHAR(100) UNIQUE NOT NULL,
    product_id INTEGER REFERENCES public.billing_stripe_product(id) ON DELETE CASCADE,
    currency VARCHAR(3) DEFAULT 'USD',
    unit_amount INTEGER NOT NULL, -- Amount in cents
    billing_scheme VARCHAR(20) DEFAULT 'per_unit',
    interval_name VARCHAR(20), -- 'month', 'year', etc.
    interval_count INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Customer information (minimal, sensitive data in separate systems)
CREATE TABLE IF NOT EXISTS public.billing_stripe_customer (
    id SERIAL PRIMARY KEY,
    stripe_customer_id VARCHAR(100) UNIQUE NOT NULL,
    user_id INTEGER NOT NULL, -- Reference to users database
    email VARCHAR(255) NOT NULL,
    currency VARCHAR(3) DEFAULT 'USD',
    balance INTEGER DEFAULT 0, -- Account balance in cents
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Subscription management
CREATE TABLE IF NOT EXISTS public.billing_stripe_subscription (
    id SERIAL PRIMARY KEY,
    stripe_subscription_id VARCHAR(100) UNIQUE NOT NULL,
    customer_id INTEGER REFERENCES public.billing_stripe_customer(id) ON DELETE CASCADE,
    price_id INTEGER REFERENCES public.billing_stripe_price(id),
    status VARCHAR(50) NOT NULL, -- 'active', 'canceled', 'past_due', etc.
    current_period_start TIMESTAMP WITH TIME ZONE,
    current_period_end TIMESTAMP WITH TIME ZONE,
    cancel_at_period_end BOOLEAN DEFAULT FALSE,
    canceled_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Payment methods (tokenized, no sensitive card data)
CREATE TABLE IF NOT EXISTS public.billing_stripe_payment_method (
    id SERIAL PRIMARY KEY,
    stripe_payment_method_id VARCHAR(100) UNIQUE NOT NULL,
    customer_id INTEGER REFERENCES public.billing_stripe_customer(id) ON DELETE CASCADE,
    type VARCHAR(20) NOT NULL, -- 'card', 'bank_account', etc.
    card_brand VARCHAR(20), -- 'visa', 'mastercard', etc. (if card)
    card_last4 VARCHAR(4), -- Last 4 digits (if card)
    card_exp_month INTEGER, -- Expiry month (if card)
    card_exp_year INTEGER, -- Expiry year (if card)
    is_default BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Invoice tracking
CREATE TABLE IF NOT EXISTS public.billing_stripe_invoice (
    id SERIAL PRIMARY KEY,
    stripe_invoice_id VARCHAR(100) UNIQUE NOT NULL,
    customer_id INTEGER REFERENCES public.billing_stripe_customer(id) ON DELETE CASCADE,
    subscription_id INTEGER REFERENCES public.billing_stripe_subscription(id),
    amount_due INTEGER NOT NULL, -- Amount in cents
    amount_paid INTEGER DEFAULT 0,
    currency VARCHAR(3) DEFAULT 'USD',
    status VARCHAR(50) NOT NULL, -- 'draft', 'open', 'paid', 'void', etc.
    invoice_pdf VARCHAR(500), -- URL to PDF
    period_start TIMESTAMP WITH TIME ZONE,
    period_end TIMESTAMP WITH TIME ZONE,
    due_date TIMESTAMP WITH TIME ZONE,
    paid_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Webhook event tracking (for audit and replay)
CREATE TABLE IF NOT EXISTS public.billing_stripe_webhook_event (
    id SERIAL PRIMARY KEY,
    stripe_event_id VARCHAR(100) UNIQUE NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    processed BOOLEAN DEFAULT FALSE,
    api_version VARCHAR(20),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    processed_at TIMESTAMP WITH TIME ZONE,
    data JSONB -- Event payload for replay capability
);

-- Usage tracking for billing calculations
CREATE TABLE IF NOT EXISTS public.billing_usage_record (
    id SERIAL PRIMARY KEY,
    customer_id INTEGER REFERENCES public.billing_stripe_customer(id) ON DELETE CASCADE,
    subscription_id INTEGER REFERENCES public.billing_stripe_subscription(id),
    usage_type VARCHAR(50) NOT NULL, -- 'api_calls', 'data_download', etc.
    quantity INTEGER NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    billed BOOLEAN DEFAULT FALSE,
    billing_period_start TIMESTAMP WITH TIME ZONE,
    billing_period_end TIMESTAMP WITH TIME ZONE
);

-- Create indexes for performance and compliance
CREATE INDEX IF NOT EXISTS idx_stripe_product_tier ON public.billing_stripe_product(tier, is_active);
CREATE INDEX IF NOT EXISTS idx_stripe_price_product ON public.billing_stripe_price(product_id, is_active);
CREATE INDEX IF NOT EXISTS idx_stripe_customer_user ON public.billing_stripe_customer(user_id);
CREATE INDEX IF NOT EXISTS idx_stripe_subscription_customer ON public.billing_stripe_subscription(customer_id, status);
CREATE INDEX IF NOT EXISTS idx_stripe_subscription_status ON public.billing_stripe_subscription(status, current_period_end);
CREATE INDEX IF NOT EXISTS idx_stripe_payment_method_customer ON public.billing_stripe_payment_method(customer_id, is_default);
CREATE INDEX IF NOT EXISTS idx_stripe_invoice_customer ON public.billing_stripe_invoice(customer_id, status);
CREATE INDEX IF NOT EXISTS idx_stripe_invoice_period ON public.billing_stripe_invoice(period_start, period_end);
CREATE INDEX IF NOT EXISTS idx_stripe_webhook_type ON public.billing_stripe_webhook_event(event_type, processed);
CREATE INDEX IF NOT EXISTS idx_usage_record_customer ON public.billing_usage_record(customer_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_usage_record_billing ON public.billing_usage_record(billed, billing_period_start);

-- Log successful initialization
SELECT 'Billing database bootstrap tables created successfully' AS bootstrap_status;