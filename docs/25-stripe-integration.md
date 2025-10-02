# Stripe Payment Integration

This document covers the complete Stripe payment integration implementation for the GIS Data Platform, including backend APIs, frontend components, webhook processing, and security considerations.

## Overview

Our Stripe integration provides:
- Subscription management for freemium tiers (Free, Pro, Enterprise)
- Secure payment processing via Stripe Checkout
- Customer portal for billing management
- Real-time webhook processing for subscription events
- Usage-based billing and limits enforcement

## Architecture

### Backend Components

#### 1. Models (`billing/models.py`)
- **StripeProduct**: Maps subscription tiers to Stripe products
- **StripePrice**: Pricing information for products (monthly/yearly)
- **StripeCustomer**: Links Django users to Stripe customers
- **StripeSubscription**: Tracks subscription status and billing periods
- **StripePaymentMethod**: Customer payment methods
- **StripeInvoice**: Invoice history and payment records
- **StripeWebhookEvent**: Webhook event processing queue

#### 2. Services (`billing/services.py`)
Centralized service layer for all Stripe API interactions:

```python
# Customer management
StripeService.create_customer(user)
StripeService.get_or_create_customer(user)

# Subscription management
StripeService.create_checkout_session(user, price_id, success_url, cancel_url)
StripeService.create_customer_portal_session(user, return_url)
StripeService.cancel_subscription(user, at_period_end=True)

# Data synchronization
StripeService.sync_subscription_from_stripe(subscription_id)
StripeService.sync_invoice_from_stripe(invoice_id)
StripeService.sync_payment_methods(user)
```

#### 3. API Endpoints (`billing/views.py`)
RESTful API for frontend integration:

- `GET /api/billing/products/` - List available subscription products
- `POST /api/billing/checkout/create-session/` - Create Stripe Checkout session
- `POST /api/billing/portal/create-session/` - Create customer portal session
- `GET /api/billing/subscription/status/` - Get user's subscription status
- `POST /api/billing/subscription/cancel/` - Cancel subscription
- `POST /api/billing/payment-methods/sync/` - Sync payment methods
- `POST /api/billing/webhooks/stripe/` - Webhook endpoint for Stripe events

#### 4. Webhook Processing (`billing/tasks.py`)
Asynchronous webhook event processing with Celery support:

- Subscription lifecycle events (created, updated, deleted)
- Payment events (succeeded, failed)
- Invoice events
- Trial ending notifications
- Checkout completion

### Frontend Components

#### 1. Stripe Configuration (`config/stripe.js`)
```javascript
import { loadStripe } from '@stripe/stripe-js';

export const stripePromise = loadStripe(process.env.REACT_APP_STRIPE_PUBLISHABLE_KEY);
export const stripeConfig = { /* appearance and locale settings */ };
```

#### 2. Billing Service (`services/billingService.js`)
Frontend API client for billing operations:
```javascript
// Usage examples
await billingService.getProducts()
await billingService.createCheckoutSession(priceId, options)
await billingService.createPortalSession(returnUrl)
await billingService.getSubscriptionStatus()
```

#### 3. Enhanced SubscriptionManager Component
React component with full Stripe integration:
- Real-time subscription status
- Usage analytics display
- One-click upgrade/downgrade
- Billing portal access
- Error handling and loading states

#### 4. Payment Callback Handler (`PaymentCallback.js`)
Handles post-payment redirects from Stripe Checkout:
- Success confirmation
- Payment cancellation handling
- Subscription activation status

## Setup Instructions

### 1. Backend Configuration

#### Environment Variables
Add to your `.env` or environment:
```bash
STRIPE_PUBLISHABLE_KEY=pk_test_...  # Your Stripe publishable key
STRIPE_SECRET_KEY=sk_test_...       # Your Stripe secret key
STRIPE_WEBHOOK_SECRET=whsec_...     # Webhook endpoint secret
STRIPE_TEST_MODE=true               # Set to false for production
FRONTEND_URL=http://localhost:3000   # For redirect URLs
```

#### Database Migration
```bash
python manage.py makemigrations billing
python manage.py migrate
```

### 2. Stripe Dashboard Setup

#### Create Products
1. Go to Stripe Dashboard > Products
2. Create products for each tier:
   - **Pro Plan**: $29.99/month
   - **Enterprise Plan**: $99.99/month
3. Note the product and price IDs

#### Create Test Data
```python
python manage.py shell
from billing.models import StripeProduct, StripePrice

# Create Pro plan
pro_product = StripeProduct.objects.create(
    stripe_product_id='prod_stripe_id_here',
    name='Pro Plan',
    description='Professional features',
    tier='pro',
    is_active=True
)

pro_price = StripePrice.objects.create(
    product=pro_product,
    stripe_price_id='price_stripe_id_here',
    unit_amount=2999,  # $29.99 in cents
    currency='usd',
    interval='month',
    is_active=True
)
```

#### Configure Webhooks
1. Go to Stripe Dashboard > Webhooks
2. Add endpoint: `https://yourdomain.com/api/billing/webhooks/stripe/`
3. Select events:
   - `customer.subscription.created`
   - `customer.subscription.updated`
   - `customer.subscription.deleted`
   - `invoice.payment_succeeded`
   - `invoice.payment_failed`
   - `checkout.session.completed`

### 3. Frontend Configuration

#### Environment Variables
```bash
REACT_APP_STRIPE_PUBLISHABLE_KEY=pk_test_...
REACT_APP_API_URL=http://localhost:8000
```

#### Install Dependencies
```bash
npm install @stripe/stripe-js @stripe/react-stripe-js
```

## Usage Examples

### Backend API Usage

#### Create Checkout Session
```python
from billing.services import StripeService

session_data = StripeService.create_checkout_session(
    user=request.user,
    price_id='price_1234567890',
    success_url='https://yourapp.com/success',
    cancel_url='https://yourapp.com/cancelled'
)

# Redirect user to session_data['checkout_url']
```

#### Handle Webhook
```python
@csrf_exempt
def stripe_webhook(request):
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    
    event = stripe.Webhook.construct_event(
        payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
    )
    
    # Process webhook asynchronously
    process_webhook_event.delay(event_id)
    
    return HttpResponse(status=200)
```

### Frontend Usage

#### Subscription Management
```javascript
import React, { useState } from 'react';
import billingService from '../services/billingService';

const UpgradeButton = ({ priceId }) => {
  const [loading, setLoading] = useState(false);

  const handleUpgrade = async () => {
    setLoading(true);
    try {
      const { checkout_url } = await billingService.createCheckoutSession(priceId);
      window.location.href = checkout_url;
    } catch (error) {
      console.error('Upgrade failed:', error);
    }
    setLoading(false);
  };

  return (
    <button onClick={handleUpgrade} disabled={loading}>
      {loading ? 'Processing...' : 'Upgrade Now'}
    </button>
  );
};
```

## Security Considerations

### 1. API Key Management
- Store Stripe secret keys in environment variables
- Never expose secret keys in frontend code
- Use different keys for test/production environments
- Rotate keys regularly

### 2. Webhook Security
- Always verify webhook signatures
- Use HTTPS endpoints only
- Implement idempotency for webhook processing
- Rate limit webhook endpoints

### 3. Frontend Security
- Validate all user inputs
- Sanitize data before API calls
- Use HTTPS in production
- Implement proper error handling

### 4. Data Protection
- Encrypt sensitive customer data
- Follow PCI DSS guidelines
- Implement audit logging
- Regular security reviews

## Testing

### Backend Testing
```bash
# Test billing system
python manage.py test_billing

# Test specific endpoints
curl -X GET http://localhost:8000/api/billing/products/ \
     -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

### Frontend Testing
```bash
# Start development server
npm start

# Navigate to dashboard subscription tab
# Test upgrade/downgrade flows
# Verify error handling
```

### Webhook Testing
Use Stripe CLI for local webhook testing:
```bash
stripe listen --forward-to localhost:8000/api/billing/webhooks/stripe/
stripe trigger customer.subscription.created
```

## Monitoring and Analytics

### Key Metrics to Track
- Subscription conversion rates
- Churn rates by tier
- Payment success/failure rates
- Webhook processing latency
- API response times

### Logging
All billing operations are logged with appropriate levels:
```python
import logging

logger = logging.getLogger(__name__)
logger.info(f"Created subscription for user {user.username}")
logger.error(f"Payment failed for user {user.username}: {error}")
```

## Troubleshooting

### Common Issues

#### 1. Webhook Signature Verification Failed
- Check webhook secret matches Stripe dashboard
- Ensure raw request body is used for verification
- Verify HTTPS is used for webhook endpoint

#### 2. Payment Method Setup Incomplete
- Ensure customer has valid payment method
- Check for expired cards
- Verify billing address requirements

#### 3. Subscription Not Activating
- Check webhook processing logs
- Verify database synchronization
- Ensure user profile updates correctly

#### 4. Frontend Errors
- Verify Stripe publishable key is correct
- Check API endpoint URLs
- Ensure proper error handling

### Debug Commands
```bash
# Check webhook events
python manage.py shell -c "
from billing.models import StripeWebhookEvent
events = StripeWebhookEvent.objects.filter(processed=False)
print(f'Unprocessed events: {events.count()}')
"

# Manually sync subscription
python manage.py shell -c "
from billing.services import StripeService
StripeService.sync_subscription_from_stripe('sub_1234567890')
"
```

## Production Deployment

### Checklist
- [ ] Set production Stripe keys
- [ ] Configure production webhook endpoints
- [ ] Set up SSL certificates
- [ ] Enable Celery for webhook processing
- [ ] Configure monitoring and alerts
- [ ] Test payment flows end-to-end
- [ ] Set up backup and recovery procedures
- [ ] Document incident response procedures

### Performance Optimization
- Use Redis for caching subscription data
- Implement database connection pooling
- Optimize webhook processing with queues
- Monitor and optimize API response times
- Use CDN for static assets

## Support and Maintenance

### Regular Tasks
- Monitor webhook processing health
- Review failed payments and retries
- Update subscription data synchronization
- Security patches and updates
- Performance monitoring and optimization

### Customer Support
- Subscription status inquiries
- Payment failure assistance
- Refund processing
- Plan change requests
- Technical integration support

---

This integration provides a robust, scalable payment system that handles the complexity of subscription billing while maintaining security and user experience best practices.