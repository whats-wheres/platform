# WhatsWhere Outseta Integration Plan - Simplified Cloud Migration

## Executive Summary

This plan replaces the complex Supabase + Stripe + custom billing architecture with Outseta as a single, comprehensive solution for authentication, user management, subscriptions, and billing. This dramatically simplifies the migration by consolidating multiple services into one mature platform, reducing development time from 6+ weeks to approximately 2 weeks.

## Architecture Comparison

### Current Migration Plan (Complex Multi-Service):
```
Frontend (React) → Supabase Auth → Django API → Railway PostgreSQL
                    ↓
                Supabase RLS + Edge Functions
                    ↓
                Stripe Webhooks + Custom Billing Logic
                    ↓
                Custom Email Service
```

**Services Required:** 6+ services
**Development Complexity:** High (JWT validation, RLS policies, webhook handling)
**Maintenance Overhead:** Multiple vendors, complex error handling

### Proposed Outseta Integration (Simplified):
```
Frontend (React) → Outseta Auth Widget → Django API → Railway PostgreSQL
                    ↓
                Outseta API (Users + Subscriptions + Billing)
```

**Services Required:** 3 services
**Development Complexity:** Low (simple API key authentication)
**Maintenance Overhead:** Single vendor for all user/billing operations

## What Outseta Replaces

### 1. Eliminates Supabase Entirely:
- **Authentication**: No JWT middleware, RLS policies, or Edge functions
- **User Management**: No user profile database tables or user management APIs
- **Session Handling**: No complex token refresh logic
- **Security**: No PII in your database - all handled by Outseta

### 2. Eliminates Stripe Integration Complexity:
- **Payment Processing**: Built-in Stripe integration with hosted checkout
- **Subscription Management**: Automatic tier changes, billing cycles, and renewals
- **Webhook Handling**: No custom webhook endpoints or event processing
- **Invoice Generation**: Automatic invoice creation and delivery
- **Payment Failures**: Built-in dunning management and retry logic

### 3. Eliminates Custom Development:
- **Authentication UI**: Pre-built, branded auth widgets
- **Billing Dashboard**: Built-in customer portal for subscription management
- **User Profile Management**: Ready-made profile management interface
- **Email System**: Transactional and marketing emails included

## Technical Integration Details

### Outseta API Architecture

**Base URL:** `https://yourcompany.outseta.com/api/v1/`

**Authentication:** Server-to-server using API Key/Secret
```
Authorization: Outseta [api-key]:[secret-key]
```

**Key Endpoints:**
- `/crm/people` - User management
- `/crm/accounts` - Account/organisation management
- `/billing/subscriptions` - Subscription data
- `/billing/invoices` - Invoice management

### Django Backend Integration

**1. Simple Authentication Middleware:**
```python
# Replace complex Supabase JWT validation
class OutsetaAuthentication(BaseAuthentication):
    def authenticate(self, request):
        # Extract access token from Authorization header
        token = self.get_token_from_header(request)
        if not token:
            return None

        # Validate token with Outseta API
        user_data = self.validate_outseta_token(token)
        if user_data:
            return (OutsetaUser(user_data), token)
        return None

    def validate_outseta_token(self, token):
        # Simple HTTP call to Outseta API
        headers = {
            'Authorization': f'Outseta {settings.OUTSETA_API_KEY}:{settings.OUTSETA_SECRET_KEY}'
        }
        response = requests.get(f'{settings.OUTSETA_API_URL}/crm/people', headers=headers)
        if response.status_code == 200:
            return response.json()
        return None
```

**2. User Context:**
```python
class OutsetaUser:
    def __init__(self, user_data):
        self.id = user_data['Uid']
        self.email = user_data['Email']
        self.subscription_tier = user_data.get('Account', {}).get('CurrentSubscription', {}).get('Plan', {}).get('PlanName', 'free')
        self.is_authenticated = True
        self.is_active = True

    def has_api_access(self):
        return self.subscription_tier in ['starter', 'professional', 'enterprise']

    def get_api_quota(self):
        quotas = {
            'free': 0,
            'starter': 1000,
            'professional': 5000,
            'enterprise': 50000
        }
        return quotas.get(self.subscription_tier, 0)
```

**3. Settings Configuration:**
```python
# Django settings for Outseta
OUTSETA_API_URL = os.getenv('OUTSETA_API_URL')
OUTSETA_API_KEY = os.getenv('OUTSETA_API_KEY')
OUTSETA_SECRET_KEY = os.getenv('OUTSETA_SECRET_KEY')
OUTSETA_DOMAIN = os.getenv('OUTSETA_DOMAIN')

# Replace complex authentication classes
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'core.auth.OutsetaAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
}

# Remove user-related apps
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'corsheaders',
    'datasets',
    'search',
    'semantic_search',
    # 'users',  # REMOVED - handled by Outseta
    # 'billing',  # REMOVED - handled by Outseta
]
```

### Frontend Integration

**1. Replace Auth Context:**
```javascript
// Remove complex Supabase auth context
// Add simple Outseta integration

// Install Outseta SDK
// npm install outseta-embedded

import OutsetaEmbedded from 'outseta-embedded';

// Configure Outseta
const outseta = OutsetaEmbedded({
  domain: process.env.REACT_APP_OUTSETA_DOMAIN
});

// Auth context becomes much simpler
const AuthContext = createContext();

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Check if user is authenticated
    const currentUser = outseta.getUser();
    setUser(currentUser);
    setLoading(false);

    // Listen for auth state changes
    outseta.onUserChange((user) => {
      setUser(user);
    });
  }, []);

  const login = () => {
    outseta.auth.open('login');
  };

  const register = () => {
    outseta.auth.open('register');
  };

  const logout = () => {
    outseta.auth.logout();
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{
      user,
      loading,
      login,
      register,
      logout,
      isAuthenticated: !!user
    }}>
      {children}
    </AuthContext.Provider>
  );
};
```

**2. API Integration:**
```javascript
// Simplified API calls with Outseta tokens
const apiRequest = async (endpoint, options = {}) => {
  const token = outseta.getAccessToken();

  const config = {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token && { 'Authorization': `Bearer ${token}` }),
      ...options.headers,
    },
  };

  const response = await fetch(`${API_BASE_URL}${endpoint}`, config);

  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`);
  }

  return response.json();
};
```

**3. Subscription Components:**
```javascript
// Built-in subscription management
const SubscriptionDashboard = () => {
  const { user } = useAuth();

  const openBilling = () => {
    outseta.billing.open();
  };

  return (
    <div className="subscription-info">
      <h3>Current Plan: {user?.subscription?.plan}</h3>
      <p>API Calls Used: {user?.usage?.apiCalls} / {user?.quota?.apiCalls}</p>
      <button onClick={openBilling}>
        Manage Subscription
      </button>
    </div>
  );
};
```

## Database Simplification

### Tables to Remove:
```sql
-- These Django tables are no longer needed
DROP TABLE IF EXISTS users_user;
DROP TABLE IF EXISTS users_profile;
DROP TABLE IF EXISTS users_apikey;
DROP TABLE IF EXISTS billing_subscription;
DROP TABLE IF EXISTS billing_customer;
DROP TABLE IF EXISTS billing_invoice;
DROP TABLE IF EXISTS django_session;
```

### Remaining Schema:
```sql
-- Only platform-specific data remains
- datasets_dataset
- datasets_coverage
- search_gazetteer
- semantic_search_embedding
- Redis cache (no user sessions)
```

**Result:** ~60% reduction in database tables and complexity

## Subscription Tier Configuration

### Outseta Plan Setup:
```
Free Tier:
- Price: £0/month
- API Calls: 0
- Web Searches: 100
- Features: Web interface only

Starter Tier:
- Price: £20/month
- API Calls: 1,000
- Web Searches: 500
- Features: Basic API access

Professional Tier:
- Price: £50/month
- API Calls: 5,000
- Web Searches: Unlimited
- Features: Advanced API access, priority support

Enterprise Tier:
- Price: £200/month
- API Calls: 50,000
- Web Searches: Unlimited
- Features: Full API access, dedicated support
```

### Django Quota Enforcement:
```python
class QuotaMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Check quota via Outseta API
            if not self.check_quota(request.user):
                return JsonResponse({
                    'error': 'API quota exceeded',
                    'upgrade_url': f'{settings.OUTSETA_DOMAIN}/billing'
                }, status=429)

        return self.get_response(request)
```

## Migration Timeline

### Phase 1: Outseta Account Setup (Days 1-2)
**Day 1:**
- Create Outseta account and configure domain
- Set up subscription plans and pricing
- Configure branded auth widgets and email templates

**Day 2:**
- Generate API keys and test basic connectivity
- Configure webhook endpoints (if needed)
- Set up development environment variables

### Phase 2: Backend Integration (Days 3-5)
**Day 3:**
- Install Outseta Python SDK or create HTTP client
- Implement OutsetaAuthentication middleware
- Remove Django user models and authentication views

**Day 4:**
- Update API endpoints to use Outseta user context
- Implement quota checking and subscription tier logic
- Test API authentication flow

**Day 5:**
- Remove billing-related code and database tables
- Update settings and environment configuration
- Deploy to Railway staging environment

### Phase 3: Frontend Integration (Days 6-8)
**Day 6:**
- Install Outseta JavaScript SDK
- Replace authentication context and components
- Implement auth widgets and subscription management

**Day 7:**
- Update API client to use Outseta tokens
- Test complete authentication flow
- Integrate billing/subscription UI components

**Day 8:**
- Update routing and protected routes
- Test end-to-end user flows
- Deploy frontend to Netlify

### Phase 4: Testing & Validation (Days 9-10)
**Day 9:**
- End-to-end testing of auth, billing, and API access
- Test subscription changes and quota enforcement
- Validate email delivery and branded experience

**Day 10:**
- Performance testing and optimization
- Security validation and penetration testing
- Documentation and handover preparation

### Phase 5: Production Deployment (Days 11-12)
**Day 11:**
- Configure production Outseta environment
- Update DNS and SSL certificates
- Deploy to production Railway and Netlify

**Day 12:**
- Go-live validation and monitoring
- User acceptance testing
- Support documentation and monitoring setup

## Cost-Benefit Analysis

### Outseta Approach Costs:
- **Outseta Start-up Tier:** £67/month (5,000 users)
- **Railway Infrastructure:** £65-105/month
- **Netlify Frontend:** £0 (free tier)
- **Domain/DNS:** £10/month
- **Total Monthly:** £142-182/month

### Original Supabase/Stripe Approach:
- **Supabase Pro:** £20-40/month
- **Railway Infrastructure:** £65-105/month
- **Stripe Processing:** 2.9% per transaction
- **Email Service:** £10-30/month
- **Development Time:** 6+ weeks
- **Total Monthly:** £95-175/month + significant development overhead

### Value Analysis:
- **Development Time Savings:** 4+ weeks (£8,000-12,000 in developer time)
- **Maintenance Reduction:** Single vendor vs. multiple service integrations
- **Feature Completeness:** Built-in CRM, help desk, marketing tools
- **Risk Reduction:** Proven billing platform vs. custom implementation

**ROI Conclusion:** Despite £20-30/month premium, Outseta saves £8,000+ in development costs and provides ongoing operational simplicity worth the investment.

## Risk Assessment & Mitigation

### Technical Risks:

**1. Vendor Lock-in**
- **Risk:** Dependency on Outseta platform
- **Mitigation:** Outseta provides data export capabilities; standard REST API enables migration
- **Fallback:** Can migrate to Supabase/Stripe if needed

**2. API Rate Limits**
- **Risk:** Outseta API limitations impacting performance
- **Mitigation:** Implement caching layer; optimize API calls
- **Monitoring:** Set up alerts for API usage patterns

**3. Service Availability**
- **Risk:** Outseta downtime affecting authentication
- **Mitigation:** Outseta has 99.9% SLA; implement graceful degradation
- **Backup:** Cache user permissions in Redis for short-term resilience

### Business Risks:

**1. Cost Scaling**
- **Risk:** Higher costs as user base grows
- **Mitigation:** Cost is predictable and scales with revenue
- **Planning:** Regular cost reviews and tier optimization

**2. Feature Limitations**
- **Risk:** Outseta may not support all required features
- **Mitigation:** Thorough evaluation of requirements vs. capabilities
- **Workaround:** Custom features can still be built on top of Outseta

## Success Metrics

### Technical KPIs:
- **Authentication Response Time:** <200ms
- **API Integration Uptime:** >99.9%
- **User Onboarding Flow Completion:** >85%
- **Subscription Change Processing:** <5 seconds

### Business KPIs:
- **Development Time Reduction:** 70% vs. original plan
- **Infrastructure Cost Control:** <£200/month total
- **User Conversion Rate:** >15% free to paid
- **Support Ticket Reduction:** 60% fewer auth/billing issues

### Operational KPIs:
- **Single Sign-On Success Rate:** >99%
- **Payment Processing Success:** >98%
- **Customer Portal Usage:** >40% monthly active usage
- **Time to Resolution (billing issues):** <24 hours

## Post-Migration Benefits

### For Development Team:
- **Reduced Complexity:** Focus on GIS features, not auth/billing infrastructure
- **Faster Iterations:** No custom billing logic to maintain or debug
- **Better Security:** Outseta handles PCI compliance and security updates

### For Users:
- **Seamless Experience:** Professional auth flows and billing management
- **Self-Service:** Built-in customer portal for subscription management
- **Reliable Billing:** Proven payment processing with automatic retries

### For Business:
- **Predictable Costs:** Fixed monthly pricing vs. complex usage calculations
- **Faster Time-to-Market:** 70% faster implementation
- **Reduced Support Load:** Outseta handles user/billing support

This integration plan transforms a complex, multi-service architecture into a streamlined, maintainable solution that allows WhatsWhere to focus on its core geospatial data platform capabilities while leveraging Outseta's mature subscription and user management infrastructure.