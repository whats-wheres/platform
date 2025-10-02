# Payment System Documentation

## Overview

The WhatsWhere GIS Platform integrates with Stripe to provide a comprehensive payment system supporting subscription billing, usage-based pricing, and secure payment processing.

## Subscription Tiers and Pricing

### Pricing Structure

| Tier | Monthly Price | Web Searches | API Calls | Overage Price |
|------|---------------|--------------|-----------|---------------|
| **Free** | $0 | 100/month | 0 | N/A |
| **Starter** | $19 | 500/month | 1,000/month | $0.02/call |
| **Pro** | $39 | Unlimited | 5,000/month | $0.02/call |
| **Enterprise** | $299 | Unlimited | 50,000/month | $0.01/call |

### Feature Matrix

| Feature | Free | Starter | Pro | Enterprise |
|---------|------|---------|-----|------------|
| Web Search | 100/month | 500/month | Unlimited | Unlimited |
| API Access | No | Yes | Yes | Yes |
| API Calls | 0 | 1,000/month | 5,000/month | 50,000/month |
| Rate Limiting | N/A | ~1-2/hour | ~7/hour | ~70/hour |
| Overage Billing | N/A | $0.02/call | $0.02/call | $0.01/call |
| Support | Community | Standard | Priority | Dedicated |
| Webhooks | No | No | Yes | Yes |
| Analytics Dashboard | Basic | Standard | Advanced | Custom |
| White Labeling | No | No | No | Yes |

## Stripe Integration Architecture

### Core Components

```python
# Billing models structure
class Subscription(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    stripe_subscription_id = models.CharField(max_length=100, unique=True)
    stripe_customer_id = models.CharField(max_length=100)
    tier = models.CharField(max_length=20, choices=TIER_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    current_period_start = models.DateTimeField()
    current_period_end = models.DateTimeField()
    cancel_at_period_end = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class UsageRecord(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    subscription = models.ForeignKey(Subscription, on_delete=models.CASCADE)
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    api_requests = models.PositiveIntegerField(default=0)
    downloads = models.PositiveIntegerField(default=0)
    storage_gb = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    overage_charges = models.DecimalField(max_digits=10, decimal_places=2, default=0)
```

### Stripe Configuration

```python
# settings.py
import stripe

stripe.api_key = os.getenv('STRIPE_SECRET_KEY')

STRIPE_PUBLISHABLE_KEY = os.getenv('STRIPE_PUBLISHABLE_KEY')
STRIPE_WEBHOOK_SECRET = os.getenv('STRIPE_WEBHOOK_SECRET')

# Stripe price IDs for each tier
STRIPE_PRICE_IDS = {
    'starter': 'price_starter_monthly',
    'pro': 'price_pro_monthly',
    'enterprise': 'price_enterprise_monthly'
}
```

## Payment Flow Implementation

### 1. Subscription Creation

```python
class SubscriptionCreateView(APIView):
    """Create a new subscription"""
    
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        tier = request.data.get('tier')
        payment_method_id = request.data.get('payment_method_id')
        
        if tier not in ['starter', 'pro', 'enterprise']:
            return Response({'error': 'Invalid tier'}, status=400)
        
        try:
            # Create or retrieve Stripe customer
            customer = self.get_or_create_stripe_customer(request.user)
            
            # Attach payment method
            stripe.PaymentMethod.attach(
                payment_method_id,
                customer=customer.id
            )
            
            # Set as default payment method
            stripe.Customer.modify(
                customer.id,
                invoice_settings={'default_payment_method': payment_method_id}
            )
            
            # Create subscription
            subscription = stripe.Subscription.create(
                customer=customer.id,
                items=[{'price': STRIPE_PRICE_IDS[tier]}],
                payment_behavior='default_incomplete',
                payment_settings={'save_default_payment_method': 'on_subscription'},
                expand=['latest_invoice.payment_intent']
            )
            
            # Create local subscription record
            local_subscription = Subscription.objects.create(
                user=request.user,
                stripe_subscription_id=subscription.id,
                stripe_customer_id=customer.id,
                tier=tier,
                status=subscription.status,
                current_period_start=datetime.fromtimestamp(
                    subscription.current_period_start, tz=timezone.utc
                ),
                current_period_end=datetime.fromtimestamp(
                    subscription.current_period_end, tz=timezone.utc
                )
            )
            
            return Response({
                'subscription_id': subscription.id,
                'client_secret': subscription.latest_invoice.payment_intent.client_secret,
                'status': subscription.status
            })
            
        except stripe.error.StripeError as e:
            logger.error(f"Stripe error: {e}")
            return Response({'error': str(e)}, status=400)
```

### 2. Frontend Payment Processing

```javascript
// React component for subscription upgrade
import { loadStripe } from '@stripe/stripe-js';
import { Elements, CardElement, useStripe, useElements } from '@stripe/react-stripe-js';

const stripePromise = loadStripe(process.env.REACT_APP_STRIPE_PUBLISHABLE_KEY);

function SubscriptionForm({ tier, price }) {
    const stripe = useStripe();
    const elements = useElements();
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState(null);

    const handleSubmit = async (event) => {
        event.preventDefault();
        setLoading(true);
        setError(null);

        if (!stripe || !elements) {
            return;
        }

        const cardElement = elements.getElement(CardElement);

        // Create payment method
        const { error: pmError, paymentMethod } = await stripe.createPaymentMethod({
            type: 'card',
            card: cardElement,
        });

        if (pmError) {
            setError(pmError.message);
            setLoading(false);
            return;
        }

        try {
            // Create subscription on backend
            const response = await fetch('/api/billing/subscription/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${authToken}`,
                },
                body: JSON.stringify({
                    tier: tier,
                    payment_method_id: paymentMethod.id,
                }),
            });

            const { client_secret, status } = await response.json();

            if (status === 'incomplete') {
                // Confirm payment
                const { error: confirmError } = await stripe.confirmCardPayment(client_secret);
                
                if (confirmError) {
                    setError(confirmError.message);
                } else {
                    // Success! Subscription is active
                    window.location.href = '/dashboard?subscription=success';
                }
            } else if (status === 'active') {
                // Subscription is immediately active
                window.location.href = '/dashboard?subscription=success';
            }
        } catch (err) {
            setError('An error occurred. Please try again.');
        }

        setLoading(false);
    };

    return (
        <form onSubmit={handleSubmit}>
            <CardElement
                options={{
                    style: {
                        base: {
                            fontSize: '16px',
                            color: '#424770',
                            '::placeholder': {
                                color: '#aab7c4',
                            },
                        },
                    },
                }}
            />
            {error && <div className="error">{error}</div>}
            <button type="submit" disabled={!stripe || loading}>
                {loading ? 'Processing...' : `Subscribe to ${tier} - $${price}/month`}
            </button>
        </form>
    );
}
```

## Webhook Handling

### Webhook Endpoint

```python
@csrf_exempt
@require_http_methods(["POST"])
def stripe_webhook(request):
    """Handle Stripe webhooks"""
    
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        logger.error("Invalid payload in Stripe webhook")
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError:
        logger.error("Invalid signature in Stripe webhook")
        return HttpResponse(status=400)
    
    # Handle the event
    if event['type'] == 'invoice.payment_succeeded':
        handle_payment_succeeded(event['data']['object'])
    elif event['type'] == 'invoice.payment_failed':
        handle_payment_failed(event['data']['object'])
    elif event['type'] == 'customer.subscription.updated':
        handle_subscription_updated(event['data']['object'])
    elif event['type'] == 'customer.subscription.deleted':
        handle_subscription_deleted(event['data']['object'])
    else:
        logger.info(f"Unhandled event type: {event['type']}")
    
    return HttpResponse(status=200)

def handle_payment_succeeded(invoice):
    """Handle successful payment"""
    subscription_id = invoice['subscription']
    
    try:
        subscription = Subscription.objects.get(
            stripe_subscription_id=subscription_id
        )
        subscription.status = 'active'
        subscription.save()
        
        # Record payment
        Payment.objects.create(
            subscription=subscription,
            stripe_invoice_id=invoice['id'],
            amount=invoice['amount_paid'] / 100,  # Convert from cents
            status='succeeded',
            period_start=datetime.fromtimestamp(
                invoice['period_start'], tz=timezone.utc
            ),
            period_end=datetime.fromtimestamp(
                invoice['period_end'], tz=timezone.utc
            )
        )
        
        # Send confirmation email
        send_payment_confirmation_email.delay(subscription.user.id, invoice['id'])
        
    except Subscription.DoesNotExist:
        logger.error(f"Subscription not found: {subscription_id}")
```

### Webhook Events Handled

| Event | Description | Action |
|-------|-------------|---------|
| `invoice.payment_succeeded` | Payment processed successfully | Activate subscription, record payment |
| `invoice.payment_failed` | Payment failed | Mark subscription as past_due, send notification |
| `customer.subscription.updated` | Subscription modified | Update local subscription data |
| `customer.subscription.deleted` | Subscription cancelled | Deactivate subscription, downgrade to free |
| `invoice.finalized` | Invoice ready for payment | Send invoice email |

## Usage-Based Billing

### Metered Billing Implementation

```python
class UsageTracker:
    """Track usage for billing purposes"""
    
    @staticmethod
    def record_api_request(user, endpoint, response_size=0):
        """Record an API request for billing"""
        
        # Get current billing period
        subscription = getattr(user, 'subscription', None)
        if not subscription:
            return
        
        period_start = subscription.current_period_start
        period_end = subscription.current_period_end
        
        # Get or create usage record
        usage, created = UsageRecord.objects.get_or_create(
            user=user,
            subscription=subscription,
            period_start=period_start,
            period_end=period_end,
            defaults={'api_requests': 0, 'downloads': 0}
        )
        
        # Increment request count
        usage.api_requests += 1
        
        # Check for overages
        tier_limits = {
            'starter': 1000,
            'pro': 5000,
            'enterprise': 50000
        }
        
        # Calculate overage charges based on tier
        overage_rates = {
            'starter': 0.02,    # $0.02 per excess API call
            'pro': 0.02,        # $0.02 per excess API call  
            'enterprise': 0.01  # $0.01 per excess API call
        }
        
        limit = tier_limits.get(subscription.tier)
        if limit and usage.api_requests > limit:
            overage = usage.api_requests - limit
            rate = overage_rates.get(subscription.tier, 0.02)
            usage.overage_charges = overage * rate
        
        usage.save()
        
        # Report usage to Stripe for metered billing
        if subscription.tier in ['pro', 'enterprise']:
            try:
                stripe.SubscriptionItem.create_usage_record(
                    subscription.stripe_subscription_item_id,
                    quantity=1,
                    timestamp=int(time.time()),
                    action='increment'
                )
            except stripe.error.StripeError as e:
                logger.error(f"Failed to report usage to Stripe: {e}")

# Middleware to track usage
class UsageTrackingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        response = self.get_response(request)
        
        # Track API usage
        if (request.path.startswith('/api/') and 
            request.user.is_authenticated and
            request.method == 'GET'):
            
            UsageTracker.record_api_request(
                user=request.user,
                endpoint=request.path,
                response_size=len(response.content)
            )
        
        return response

## Overage Billing System

### Overview

WhatsWhere implements automatic overage billing for API usage beyond monthly limits. This ensures fair usage while providing flexibility for users with varying needs.

### Overage Rates by Tier

| Tier | Monthly API Limit | Overage Rate | Use Case |
|------|------------------|--------------|----------|
| **Free** | 0 calls | $0.05/call | Unauthorized usage prevention |
| **Starter** | 1,000 calls | $0.02/call | Small projects and testing |
| **Pro** | 5,000 calls | $0.02/call | Professional applications |
| **Enterprise** | 50,000 calls | $0.01/call | High-volume applications |

### Automatic Billing Process

```python
class OverageBillingService:
    """Service for calculating and billing API overages"""
    
    @staticmethod
    def calculate_monthly_overages(user, billing_period):
        """Calculate overage charges for a billing period"""
        
        usage = MonthlyUsage.objects.get(
            user=user,
            month=billing_period
        )
        
        profile = user.profile
        tier_limits = {
            'free': 0,
            'starter': 1000,
            'pro': 5000,
            'enterprise': 50000,
        }
        
        overage_rates = {
            'free': 0.05,      # Discourage unauthorized usage
            'starter': 0.02,   # Standard overage rate
            'pro': 0.02,       # Standard overage rate
            'enterprise': 0.01 # Volume discount
        }
        
        limit = tier_limits.get(profile.subscription_tier, 0)
        rate = overage_rates.get(profile.subscription_tier, 0.02)
        
        if usage.api_call_count > limit:
            excess_calls = usage.api_call_count - limit
            overage_charge = excess_calls * rate
            
            return {
                'excess_calls': excess_calls,
                'overage_charge': overage_charge,
                'rate': rate
            }
        
        return {'excess_calls': 0, 'overage_charge': 0, 'rate': rate}
    
    @staticmethod
    def create_overage_invoice(user, overage_data):
        """Create Stripe invoice for overage charges"""
        
        if overage_data['overage_charge'] <= 0:
            return None
        
        try:
            # Create invoice item
            stripe.InvoiceItem.create(
                customer=user.profile.stripe_customer_id,
                amount=int(overage_data['overage_charge'] * 100),  # Convert to cents
                currency='usd',
                description=f"API overage charges - {overage_data['excess_calls']} calls @ ${overage_data['rate']:.2f} each"
            )
            
            # Create and send invoice
            invoice = stripe.Invoice.create(
                customer=user.profile.stripe_customer_id,
                auto_advance=True,
                description="WhatsWhere API Overage Charges"
            )
            
            return invoice
            
        except stripe.error.StripeError as e:
            logger.error(f"Failed to create overage invoice: {e}")
            return None
```

### Overage Prevention

```python
# Middleware to prevent excessive usage
class OveragePreventionMiddleware:
    """Prevent users from exceeding reasonable overage limits"""
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        if self.should_check_overage(request):
            if not self.check_overage_limit(request.user):
                return JsonResponse({
                    'error': 'Usage limit exceeded',
                    'message': 'Monthly API limit exceeded. Please upgrade or contact support.',
                    'upgrade_url': '/pricing'
                }, status=429)
        
        return self.get_response(request)
    
    def should_check_overage(self, request):
        return (request.path.startswith('/api/') and 
                request.user.is_authenticated and
                request.method in ['GET', 'POST'])
    
    def check_overage_limit(self, user):
        """Check if user is within acceptable overage limits"""
        
        current_usage = user.profile.get_monthly_usage()
        tier_limit = user.profile.monthly_api_limit
        
        # Allow up to 10x the tier limit as overage (prevents abuse)
        max_allowed = tier_limit * 10 if tier_limit > 0 else 100
        
        return current_usage.api_call_count <= max_allowed
```

### User Communication

```python
# Email notifications for overage usage
class OverageNotificationService:
    """Send notifications about overage usage"""
    
    @staticmethod
    def send_overage_warning(user, usage_percentage):
        """Send warning when approaching limits"""
        
        if usage_percentage >= 90:
            send_email_template(
                user.email,
                'usage_warning_90',
                {
                    'user': user,
                    'current_usage': user.profile.get_monthly_usage(),
                    'tier_limit': user.profile.monthly_api_limit,
                    'overage_rate': get_overage_rate(user.profile.subscription_tier),
                    'upgrade_url': f'{settings.FRONTEND_URL}/pricing'
                }
            )
    
    @staticmethod
    def send_overage_invoice_notification(user, invoice_amount):
        """Send notification when overage charges are billed"""
        
        send_email_template(
            user.email,
            'overage_billed',
            {
                'user': user,
                'invoice_amount': invoice_amount,
                'billing_portal_url': f'{settings.FRONTEND_URL}/billing',
                'support_url': f'{settings.FRONTEND_URL}/support'
            }
        )
```
```

## Invoice and Receipt Management

### Invoice Generation

```python
class InvoiceService:
    """Service for generating and managing invoices"""
    
    @staticmethod
    def generate_usage_invoice(subscription, period_start, period_end):
        """Generate invoice for usage-based charges"""
        
        usage_records = UsageRecord.objects.filter(
            subscription=subscription,
            period_start=period_start,
            period_end=period_end
        )
        
        total_overage = sum(record.overage_charges for record in usage_records)
        
        if total_overage > 0:
            # Create Stripe invoice item for overages
            stripe.InvoiceItem.create(
                customer=subscription.stripe_customer_id,
                amount=int(total_overage * 100),  # Convert to cents
                currency='usd',
                description=f'Usage overages for {period_start.strftime("%B %Y")}'
            )
            
            # Create and finalize invoice
            invoice = stripe.Invoice.create(
                customer=subscription.stripe_customer_id,
                auto_advance=True  # Automatically finalize and pay
            )
            
            return invoice
        
        return None
```

### Receipt Email Templates

```html
<!-- Email template for payment confirmation -->
<div style="max-width: 600px; margin: 0 auto; font-family: Arial, sans-serif;">
    <h2>Payment Confirmation - WhatsWhere GIS Platform</h2>
    
    <p>Dear {{ user.first_name }},</p>
    
    <p>Thank you for your payment! Your subscription has been successfully processed.</p>
    
    <div style="background: #f5f5f5; padding: 20px; border-radius: 8px; margin: 20px 0;">
        <h3>Payment Details</h3>
        <p><strong>Plan:</strong> {{ subscription.tier|title }} Plan</p>
        <p><strong>Amount:</strong> ${{ amount }}</p>
        <p><strong>Period:</strong> {{ period_start|date:"M d, Y" }} - {{ period_end|date:"M d, Y" }}</p>
        <p><strong>Invoice ID:</strong> {{ invoice_id }}</p>
    </div>
    
    <p>Your subscription is now active and you have full access to all {{ subscription.tier }} features.</p>
    
    <p>
        <a href="{{ dashboard_url }}" style="background: #007cba; color: white; padding: 12px 24px; text-decoration: none; border-radius: 4px;">
            View Dashboard
        </a>
    </p>
    
    <p>Best regards,<br>The WhatsWhere Team</p>
</div>
```

## Security and Compliance

### Payment Security Checklist

- [ ] **PCI Compliance**: All payment data handled by Stripe (PCI DSS Level 1)
- [ ] **SSL/TLS**: All payment pages served over HTTPS
- [ ] **Webhook Security**: Stripe webhook signatures verified
- [ ] **API Security**: Stripe API keys properly secured
- [ ] **Data Minimization**: No payment card data stored locally
- [ ] **Audit Logging**: All payment events logged for compliance
- [ ] **Testing**: Separate test/live environments for Stripe

### Environment Configuration

```bash
# Production Stripe keys
STRIPE_PUBLISHABLE_KEY=pk_live_...
STRIPE_SECRET_KEY=sk_live_...
STRIPE_WEBHOOK_SECRET=whsec_...

# Test environment
STRIPE_PUBLISHABLE_KEY=pk_test_...
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...
```

### Data Protection

```python
# Encrypt sensitive data in database
from cryptography.fernet import Fernet

class EncryptedStripeCustomerID(models.CharField):
    """Encrypted field for storing Stripe customer IDs"""
    
    def to_python(self, value):
        if value is None:
            return value
        # Decrypt value when reading from database
        return decrypt_value(value)
    
    def get_prep_value(self, value):
        if value is None:
            return value
        # Encrypt value when saving to database
        return encrypt_value(value)
```

## Testing and Development

### Test Environment Setup

```python
# Use Stripe test mode for development
import stripe
stripe.api_key = "sk_test_your_test_secret_key"

# Test card numbers
TEST_CARDS = {
    'visa': '4242424242424242',
    'visa_debit': '4000056655665556',
    'mastercard': '5555555555554444',
    'declined': '4000000000000002'
}
```

### Automated Testing

```python
class PaymentTestCase(TestCase):
    """Test payment functionality"""
    
    def setUp(self):
        stripe.api_key = settings.STRIPE_TEST_SECRET_KEY
        self.user = User.objects.create_user(
            email='test@example.com',
            password='testpass123'
        )
    
    @patch('stripe.Customer.create')
    @patch('stripe.Subscription.create')
    def test_create_subscription(self, mock_subscription, mock_customer):
        """Test subscription creation"""
        
        # Mock Stripe responses
        mock_customer.return_value = MagicMock(id='cus_test123')
        mock_subscription.return_value = MagicMock(
            id='sub_test123',
            status='active',
            current_period_start=1640995200,
            current_period_end=1643673600
        )
        
        # Test subscription creation
        response = self.client.post('/api/billing/subscription/', {
            'tier': 'starter',
            'payment_method_id': 'pm_test123'
        }, HTTP_AUTHORIZATION=f'Bearer {self.get_auth_token()}')
        
        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            Subscription.objects.filter(user=self.user).exists()
        )
```

## Monitoring and Analytics

### Payment Analytics Dashboard

```python
class PaymentAnalytics:
    """Analytics for payment and subscription data"""
    
    @staticmethod
    def get_revenue_metrics(start_date, end_date):
        """Get revenue metrics for date range"""
        
        payments = Payment.objects.filter(
            created_at__range=[start_date, end_date],
            status='succeeded'
        )
        
        return {
            'total_revenue': payments.aggregate(Sum('amount'))['amount__sum'] or 0,
            'subscription_count': payments.count(),
            'average_revenue_per_user': payments.aggregate(Avg('amount'))['amount__avg'] or 0,
            'revenue_by_tier': payments.values('subscription__tier').annotate(
                revenue=Sum('amount'),
                count=Count('id')
            )
        }
    
    @staticmethod
    def get_churn_metrics():
        """Calculate subscription churn rate"""
        
        last_month = timezone.now() - timedelta(days=30)
        
        active_last_month = Subscription.objects.filter(
            created_at__lt=last_month,
            status='active'
        ).count()
        
        cancelled_this_month = Subscription.objects.filter(
            updated_at__gte=last_month,
            status='cancelled'
        ).count()
        
        churn_rate = (cancelled_this_month / active_last_month * 100) if active_last_month > 0 else 0
        
        return {
            'churn_rate': churn_rate,
            'active_last_month': active_last_month,
            'cancelled_this_month': cancelled_this_month
        }
```

This payment system provides a complete solution for subscription billing with Stripe, including secure payment processing, usage tracking, and comprehensive analytics.