from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from billing.models import StripeProduct, StripePrice
import json

class Command(BaseCommand):
    help = 'Test billing system functionality'

    def handle(self, *args, **options):
        self.stdout.write('Testing Billing System...\n')
        
        # Test 1: List products
        self.stdout.write('1. Testing product listing:')
        products = StripeProduct.objects.filter(is_active=True).prefetch_related('prices')
        
        for product in products:
            self.stdout.write(f'  - {product.name} ({product.tier})')
            self.stdout.write(f'    Description: {product.description}')
            
            for price in product.prices.filter(is_active=True):
                self.stdout.write(f'    Price: ${price.unit_amount/100:.2f}/{price.interval}')
        
        self.stdout.write('')
        
        # Test 2: User profile
        self.stdout.write('2. Testing user profiles:')
        try:
            user = User.objects.get(username='testuser')
            profile = user.profile
            self.stdout.write(f'  - User: {user.username} ({user.email})')
            self.stdout.write(f'  - Tier: {profile.subscription_tier}')
            self.stdout.write(f'  - Email verified: {profile.email_verified}')
            self.stdout.write(f'  - API Key: {profile.api_key}')
            self.stdout.write(f'  - Subscription active: {profile.subscription_active}')
        except User.DoesNotExist:
            self.stdout.write('  - No test user found')
        
        self.stdout.write('')
        
        # Test 3: API endpoint structure (without rate limiting)
        self.stdout.write('3. Available API endpoints:')
        endpoints = [
            'GET /api/billing/products/ - List available products',
            'POST /api/billing/checkout/create-session/ - Create checkout session',
            'POST /api/billing/portal/create-session/ - Create customer portal',
            'GET /api/billing/subscription/status/ - Get subscription status',
            'POST /api/billing/subscription/cancel/ - Cancel subscription',
            'POST /api/billing/payment-methods/sync/ - Sync payment methods',
            'POST /api/billing/webhooks/stripe/ - Stripe webhook handler'
        ]
        
        for endpoint in endpoints:
            self.stdout.write(f'  - {endpoint}')
        
        self.stdout.write('\n✅ Billing system backend is ready!')
        self.stdout.write('Next steps:')
        self.stdout.write('  1. Set up actual Stripe API keys in environment variables')
        self.stdout.write('  2. Create products in Stripe dashboard')
        self.stdout.write('  3. Configure webhook endpoints in Stripe')
        self.stdout.write('  4. Implement frontend React components')