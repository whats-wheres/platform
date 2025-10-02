# Pricing Tiers & Freemium Implementation

## 🎯 Business Model Overview

The GIS Data Platform implements a freemium SaaS model with three distinct tiers designed to capture value from different user segments while providing a clear upgrade path.

## 💰 Pricing Structure

### **Free Tier - Data Explorer**
**Target**: Individual researchers, students, small projects

**Pricing**: $0/month
**Limits**:
- 100 dataset searches per month
- Basic dataset access (public datasets only)
- Standard map visualization
- Community support (forum/documentation)
- 5 saved searches
- No API access

**Technical Implementation**:
```python
FREE_TIER_LIMITS = {
    'monthly_searches': 100,
    'api_calls': 0,
    'saved_searches': 5,
    'concurrent_sessions': 1,
    'export_formats': ['CSV'],
    'premium_datasets': False,
    'priority_support': False
}
```

### **Pro Tier - Professional Research**  
**Target**: GIS professionals, consultants, small businesses

**Pricing**: $29/month or $290/year (2 months free)
**Limits**:
- Unlimited dataset searches
- Access to premium datasets (high-res imagery, real-time data)
- Advanced filtering and analytics
- API access: 10,000 requests/month
- 100 saved searches
- Priority email support
- Export to all formats (GeoJSON, Shapefile, GeoTIFF, etc.)
- Bulk download capabilities

**Technical Implementation**:
```python
PRO_TIER_LIMITS = {
    'monthly_searches': float('inf'),  # Unlimited
    'api_calls': 10000,
    'saved_searches': 100,
    'concurrent_sessions': 3,
    'export_formats': ['CSV', 'GeoJSON', 'Shapefile', 'GeoTIFF', 'KML'],
    'premium_datasets': True,
    'priority_support': True,
    'bulk_download': True
}
```

### **Enterprise Tier - Custom Solutions**
**Target**: Large organizations, government agencies, enterprise clients

**Pricing**: Starting at $299/month (custom pricing for high-volume)
**Features**:
- Everything in Pro
- API access: 100,000+ requests/month
- Custom data ingestion and processing
- White-label solutions
- Dedicated account manager
- SLA guarantees (99.9% uptime)
- Custom integrations and webhooks
- On-premise deployment options
- Advanced analytics and reporting

**Technical Implementation**:
```python
ENTERPRISE_TIER_LIMITS = {
    'monthly_searches': float('inf'),
    'api_calls': 100000,
    'saved_searches': float('inf'),
    'concurrent_sessions': 10,
    'export_formats': 'all',
    'premium_datasets': True,
    'priority_support': True,
    'bulk_download': True,
    'custom_integrations': True,
    'white_label': True,
    'dedicated_support': True
}
```

## 🏗️ Technical Implementation

### **Tier Management Model**
```python
# File: api/billing/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta

class SubscriptionTier(models.Model):
    """Define available subscription tiers"""
    name = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(unique=True)
    price_monthly = models.DecimalField(max_digits=10, decimal_places=2)
    price_yearly = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Usage limits
    monthly_search_limit = models.IntegerField()
    monthly_api_limit = models.IntegerField()
    saved_search_limit = models.IntegerField()
    concurrent_session_limit = models.IntegerField()
    
    # Feature flags
    premium_datasets_access = models.BooleanField(default=False)
    api_access = models.BooleanField(default=False)
    bulk_download = models.BooleanField(default=False)
    priority_support = models.BooleanField(default=False)
    white_label_access = models.BooleanField(default=False)
    
    # Metadata
    description = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - ${self.price_monthly}/month"

class UserSubscription(models.Model):
    """Track user subscriptions and billing"""
    SUBSCRIPTION_STATUS = [
        ('active', 'Active'),
        ('past_due', 'Past Due'),
        ('canceled', 'Canceled'),
        ('paused', 'Paused'),
        ('trial', 'Trial'),
    ]
    
    BILLING_CYCLE = [
        ('monthly', 'Monthly'),
        ('yearly', 'Yearly'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    tier = models.ForeignKey(SubscriptionTier, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=SUBSCRIPTION_STATUS)
    billing_cycle = models.CharField(max_length=10, choices=BILLING_CYCLE)
    
    # Billing information
    stripe_subscription_id = models.CharField(max_length=100, null=True, blank=True)
    stripe_customer_id = models.CharField(max_length=100, null=True, blank=True)
    current_period_start = models.DateTimeField()
    current_period_end = models.DateTimeField()
    
    # Trial information
    trial_start = models.DateTimeField(null=True, blank=True)
    trial_end = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def is_active(self):
        """Check if subscription is currently active"""
        now = timezone.now()
        return (
            self.status in ['active', 'trial'] and 
            self.current_period_end > now
        )
    
    def is_in_trial(self):
        """Check if user is in trial period"""
        if not self.trial_end:
            return False
        return timezone.now() < self.trial_end
    
    def days_until_renewal(self):
        """Calculate days until next billing cycle"""
        if not self.current_period_end:
            return 0
        delta = self.current_period_end - timezone.now()
        return max(0, delta.days)
    
    def get_usage_limits(self):
        """Get current usage limits based on tier"""
        return {
            'searches': self.tier.monthly_search_limit,
            'api_calls': self.tier.monthly_api_limit,
            'saved_searches': self.tier.saved_search_limit,
            'features': {
                'premium_datasets': self.tier.premium_datasets_access,
                'api_access': self.tier.api_access,
                'bulk_download': self.tier.bulk_download,
                'priority_support': self.tier.priority_support,
                'white_label': self.tier.white_label_access,
            }
        }

class UsageTracker(models.Model):
    """Track monthly usage for billing and limits"""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    month = models.DateField()  # First day of month
    
    # Usage counters
    search_count = models.IntegerField(default=0)
    api_call_count = models.IntegerField(default=0)
    export_count = models.IntegerField(default=0)
    
    # Reset tracking
    last_reset = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'month']
    
    def increment_search(self, count=1):
        """Safely increment search counter"""
        self.search_count += count
        self.save(update_fields=['search_count'])
    
    def increment_api_call(self, count=1):
        """Safely increment API call counter"""
        self.api_call_count += count
        self.save(update_fields=['api_call_count'])
    
    def reset_monthly(self):
        """Reset counters for new month"""
        self.search_count = 0
        self.api_call_count = 0
        self.export_count = 0
        self.last_reset = timezone.now()
        self.save()
```

### **Tier Enforcement Middleware**
```python
# File: api/billing/middleware.py
from django.http import JsonResponse
from django.utils import timezone
from .models import UserSubscription, UsageTracker
import logging

logger = logging.getLogger(__name__)

class SubscriptionMiddleware:
    """Enforce subscription limits on API requests"""
    
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Skip for unauthenticated requests
        if not request.user.is_authenticated:
            return self.get_response(request)
        
        # Check subscription status
        if not self.check_subscription_active(request.user):
            return JsonResponse({
                'error': 'Subscription expired or inactive',
                'upgrade_url': '/pricing/',
                'code': 'SUBSCRIPTION_INACTIVE'
            }, status=402)
        
        # Check usage limits for API endpoints
        if request.path.startswith('/api/datasets/'):
            limit_check = self.check_usage_limits(request.user, 'search')
            if not limit_check['allowed']:
                return JsonResponse({
                    'error': limit_check['message'],
                    'usage': limit_check['usage'],
                    'upgrade_url': '/pricing/',
                    'code': 'USAGE_LIMIT_EXCEEDED'
                }, status=429)
        
        response = self.get_response(request)
        
        # Track usage after successful request
        if response.status_code == 200 and request.path.startswith('/api/datasets/'):
            self.track_usage(request.user, 'search')
        
        return response
    
    def check_subscription_active(self, user):
        """Check if user has active subscription"""
        try:
            subscription = UserSubscription.objects.get(user=user)
            return subscription.is_active()
        except UserSubscription.DoesNotExist:
            # Create free tier subscription for new users
            from .utils import create_free_subscription
            create_free_subscription(user)
            return True
    
    def check_usage_limits(self, user, usage_type):
        """Check if user has exceeded usage limits"""
        try:
            subscription = UserSubscription.objects.get(user=user)
            limits = subscription.get_usage_limits()
            
            # Get current month's usage
            now = timezone.now()
            month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            
            usage, _ = UsageTracker.objects.get_or_create(
                user=user,
                month=month_start.date(),
                defaults={'search_count': 0, 'api_call_count': 0}
            )
            
            if usage_type == 'search':
                limit = limits['searches']
                current = usage.search_count
                
                if limit != float('inf') and current >= limit:
                    return {
                        'allowed': False,
                        'message': f'Monthly search limit exceeded ({current}/{limit})',
                        'usage': {
                            'current': current,
                            'limit': limit,
                            'type': 'searches'
                        }
                    }
            
            elif usage_type == 'api':
                limit = limits['api_calls'] 
                current = usage.api_call_count
                
                if limit != float('inf') and current >= limit:
                    return {
                        'allowed': False,
                        'message': f'Monthly API limit exceeded ({current}/{limit})',
                        'usage': {
                            'current': current,
                            'limit': limit,
                            'type': 'api_calls'
                        }
                    }
            
            return {
                'allowed': True,
                'usage': {
                    'searches': {'current': usage.search_count, 'limit': limits['searches']},
                    'api_calls': {'current': usage.api_call_count, 'limit': limits['api_calls']}
                }
            }
            
        except Exception as e:
            logger.error(f"Error checking usage limits: {str(e)}")
            return {'allowed': True}  # Allow on error to prevent blocking
    
    def track_usage(self, user, usage_type):
        """Record usage for billing and limit tracking"""
        try:
            now = timezone.now()
            month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            
            usage, _ = UsageTracker.objects.get_or_create(
                user=user,
                month=month_start.date(),
                defaults={'search_count': 0, 'api_call_count': 0}
            )
            
            if usage_type == 'search':
                usage.increment_search()
            elif usage_type == 'api':
                usage.increment_api_call()
                
        except Exception as e:
            logger.error(f"Error tracking usage: {str(e)}")
```

### **Pricing API Endpoints**
```python
# File: api/billing/views.py
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from .models import SubscriptionTier, UserSubscription, UsageTracker
from .serializers import SubscriptionTierSerializer, UsageSerializer
from django.utils import timezone

@api_view(['GET'])
@permission_classes([AllowAny])
def get_pricing_tiers(request):
    """Get all available pricing tiers for display"""
    tiers = SubscriptionTier.objects.filter(is_active=True).order_by('price_monthly')
    serializer = SubscriptionTierSerializer(tiers, many=True)
    
    return Response({
        'tiers': serializer.data,
        'currency': 'USD',
        'trial_days': 14
    })

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_user_subscription(request):
    """Get current user's subscription details"""
    try:
        subscription = UserSubscription.objects.get(user=request.user)
        usage = get_current_usage(request.user)
        
        return Response({
            'subscription': {
                'tier': subscription.tier.name,
                'status': subscription.status,
                'billing_cycle': subscription.billing_cycle,
                'current_period_end': subscription.current_period_end,
                'days_until_renewal': subscription.days_until_renewal(),
                'is_trial': subscription.is_in_trial(),
                'limits': subscription.get_usage_limits()
            },
            'usage': usage
        })
        
    except UserSubscription.DoesNotExist:
        return Response({
            'error': 'No subscription found'
        }, status=status.HTTP_404_NOT_FOUND)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_usage_analytics(request):
    """Get detailed usage analytics for user dashboard"""
    user = request.user
    
    # Get last 6 months of usage
    usage_history = UsageTracker.objects.filter(
        user=user
    ).order_by('-month')[:6]
    
    serializer = UsageSerializer(usage_history, many=True)
    
    # Calculate usage trends
    current_month = get_current_usage(user)
    subscription = UserSubscription.objects.get(user=user)
    limits = subscription.get_usage_limits()
    
    return Response({
        'current_month': current_month,
        'limits': limits,
        'history': serializer.data,
        'recommendations': get_upgrade_recommendations(current_month, limits)
    })

def get_current_usage(user):
    """Get current month's usage statistics"""
    now = timezone.now()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    try:
        usage = UsageTracker.objects.get(user=user, month=month_start.date())
        return {
            'searches': usage.search_count,
            'api_calls': usage.api_call_count,
            'exports': usage.export_count,
            'month': month_start.strftime('%Y-%m')
        }
    except UsageTracker.DoesNotExist:
        return {
            'searches': 0,
            'api_calls': 0, 
            'exports': 0,
            'month': month_start.strftime('%Y-%m')
        }

def get_upgrade_recommendations(usage, limits):
    """Suggest plan upgrades based on usage patterns"""
    recommendations = []
    
    # Check if approaching limits
    search_usage_percent = usage['searches'] / limits['searches'] if limits['searches'] != float('inf') else 0
    api_usage_percent = usage['api_calls'] / limits['api_calls'] if limits['api_calls'] != float('inf') else 0
    
    if search_usage_percent > 0.8:
        recommendations.append({
            'type': 'upgrade',
            'reason': 'approaching_search_limit',
            'message': 'You\'ve used 80% of your monthly searches. Consider upgrading for unlimited access.',
            'suggested_tier': 'pro'
        })
    
    if api_usage_percent > 0.8:
        recommendations.append({
            'type': 'upgrade', 
            'reason': 'approaching_api_limit',
            'message': 'You\'re approaching your API usage limit. Upgrade for higher limits.',
            'suggested_tier': 'pro' if limits['api_calls'] < 10000 else 'enterprise'
        })
    
    return recommendations
```

## 🎨 Frontend Pricing Display

### **Pricing Page Component**
```jsx
// File: frontend/src/components/PricingPage.js
import React, { useState, useEffect } from 'react';
import { CheckIcon, XMarkIcon } from '@heroicons/react/24/outline';
import { useAuth } from '../contexts/AuthContext';

const PricingPage = () => {
  const [tiers, setTiers] = useState([]);
  const [billingCycle, setBillingCycle] = useState('monthly');
  const [loading, setLoading] = useState(true);
  const { user } = useAuth();

  useEffect(() => {
    fetchPricingTiers();
  }, []);

  const fetchPricingTiers = async () => {
    try {
      const response = await fetch('/api/billing/tiers/');
      const data = await response.json();
      setTiers(data.tiers);
      setLoading(false);
    } catch (error) {
      console.error('Failed to fetch pricing:', error);
      setLoading(false);
    }
  };

  const getTierPrice = (tier) => {
    return billingCycle === 'yearly' ? tier.price_yearly : tier.price_monthly;
  };

  const getYearlySavings = (tier) => {
    const monthlyTotal = tier.price_monthly * 12;
    const yearlyPrice = tier.price_yearly;
    return monthlyTotal - yearlyPrice;
  };

  if (loading) {
    return <div className="flex justify-center py-20">Loading pricing...</div>;
  }

  return (
    <div className="bg-white py-20">
      <div className="max-w-7xl mx-auto px-6 xl:px-12">
        {/* Header */}
        <div className="text-center mb-16">
          <h1 className="text-4xl font-bold text-slate-900 mb-4">
            Simple, Transparent Pricing
          </h1>
          <p className="text-xl text-slate-600 max-w-3xl mx-auto">
            Choose the plan that fits your needs. Start free and upgrade as you grow.
          </p>
          
          {/* Billing Toggle */}
          <div className="flex items-center justify-center mt-8">
            <span className={`mr-3 ${billingCycle === 'monthly' ? 'text-slate-900' : 'text-slate-500'}`}>
              Monthly
            </span>
            <button
              onClick={() => setBillingCycle(billingCycle === 'monthly' ? 'yearly' : 'monthly')}
              className="relative inline-flex h-6 w-11 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none bg-blue-600"
            >
              <span 
                className={`pointer-events-none inline-block h-5 w-5 rounded-full bg-white shadow transform ring-0 transition duration-200 ease-in-out ${
                  billingCycle === 'yearly' ? 'translate-x-5' : 'translate-x-0'
                }`}
              />
            </button>
            <span className={`ml-3 ${billingCycle === 'yearly' ? 'text-slate-900' : 'text-slate-500'}`}>
              Yearly
              <span className="ml-1 text-sm text-green-600 font-medium">Save 20%</span>
            </span>
          </div>
        </div>

        {/* Pricing Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8 max-w-6xl mx-auto">
          {tiers.map((tier, index) => (
            <PricingCard
              key={tier.id}
              tier={tier}
              price={getTierPrice(tier)}
              billingCycle={billingCycle}
              isPopular={tier.slug === 'pro'}
              savings={billingCycle === 'yearly' ? getYearlySavings(tier) : 0}
              currentUserTier={user?.subscription_tier}
            />
          ))}
        </div>

        {/* FAQ Section */}
        <div className="mt-20">
          <h2 className="text-2xl font-bold text-center mb-12">Frequently Asked Questions</h2>
          <div className="max-w-3xl mx-auto space-y-8">
            <FAQItem 
              question="Can I change plans at any time?"
              answer="Yes, you can upgrade or downgrade your plan at any time. Changes take effect immediately with prorated billing."
            />
            <FAQItem
              question="What happens when I exceed my usage limits?"
              answer="Free tier users will be prompted to upgrade. Pro and Enterprise users can purchase additional usage or upgrade to a higher tier."
            />
            <FAQItem
              question="Do you offer refunds?"
              answer="We offer a 30-day money-back guarantee for all paid plans. Contact support for refund requests."
            />
          </div>
        </div>
      </div>
    </div>
  );
};

const PricingCard = ({ tier, price, billingCycle, isPopular, savings, currentUserTier }) => {
  const isCurrentTier = currentUserTier === tier.slug;
  
  return (
    <div className={`relative bg-white rounded-lg border-2 p-8 ${
      isPopular ? 'border-blue-500 shadow-lg' : 'border-slate-200'
    }`}>
      {isPopular && (
        <div className="absolute top-0 left-1/2 transform -translate-x-1/2 -translate-y-1/2">
          <span className="bg-blue-500 text-white px-4 py-1 rounded-full text-sm font-medium">
            Most Popular
          </span>
        </div>
      )}
      
      <div className="text-center">
        <h3 className="text-2xl font-bold text-slate-900 mb-2">{tier.name}</h3>
        <div className="mb-4">
          <span className="text-5xl font-bold text-slate-900">
            ${price}
          </span>
          <span className="text-slate-500 ml-1">
            /{billingCycle === 'yearly' ? 'year' : 'month'}
          </span>
        </div>
        
        {savings > 0 && (
          <div className="text-green-600 text-sm mb-6">
            Save ${savings}/year with yearly billing
          </div>
        )}
        
        <p className="text-slate-600 mb-8">{tier.description}</p>
        
        <button
          className={`w-full py-3 px-4 rounded-lg font-semibold ${
            isCurrentTier
              ? 'bg-slate-100 text-slate-500 cursor-not-allowed'
              : isPopular
              ? 'bg-blue-600 text-white hover:bg-blue-700'
              : 'bg-white text-blue-600 border border-blue-600 hover:bg-blue-50'
          }`}
          disabled={isCurrentTier}
        >
          {isCurrentTier ? 'Current Plan' : tier.price_monthly === 0 ? 'Get Started' : 'Start Free Trial'}
        </button>
      </div>
      
      <div className="mt-8 space-y-4">
        <FeatureList tier={tier} />
      </div>
    </div>
  );
};
```