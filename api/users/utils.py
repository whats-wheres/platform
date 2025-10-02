import time
import logging
from datetime import datetime, timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from django.core.cache import cache
from django.conf import settings
from .models import APIUsage, MonthlyUsage, UserProfile

logger = logging.getLogger(__name__)

class UsageTracker:
    """Centralized usage tracking utilities"""
    
    @staticmethod
    def track_search(user, search_query, result_count=0, location_type=None):
        """Track search usage for a user"""
        try:
            if user.is_anonymous:
                return
            
            # Update monthly usage
            profile = user.profile
            monthly_usage = profile.get_monthly_usage()
            monthly_usage.increment_search()
            
            # Log search details
            logger.info(f"Search tracked: {user.username} - '{search_query}' - {result_count} results")
            
            # Optional: Store detailed search analytics
            cache_key = f"search_analytics:{user.id}:{datetime.now().strftime('%Y-%m-%d')}"
            daily_searches = cache.get(cache_key, [])
            daily_searches.append({
                'query': search_query,
                'timestamp': timezone.now().isoformat(),
                'result_count': result_count,
                'location_type': location_type
            })
            
            # Keep only last 100 searches per day to limit memory
            if len(daily_searches) > 100:
                daily_searches = daily_searches[-100:]
            
            cache.set(cache_key, daily_searches, timeout=86400)  # 24 hours
            
        except Exception as e:
            logger.error(f"Failed to track search usage: {str(e)}")
    
    @staticmethod
    def track_export(user, dataset_id, export_format, file_size_bytes=0):
        """Track data export usage for a user"""
        try:
            if user.is_anonymous:
                return
            
            # Update monthly usage
            profile = user.profile
            monthly_usage = profile.get_monthly_usage()
            monthly_usage.increment_export()
            
            # Log export details
            logger.info(f"Export tracked: {user.username} - Dataset {dataset_id} - Format: {export_format}")
            
            # Store export analytics
            cache_key = f"export_analytics:{user.id}:{datetime.now().strftime('%Y-%m-%d')}"
            daily_exports = cache.get(cache_key, [])
            daily_exports.append({
                'dataset_id': dataset_id,
                'format': export_format,
                'timestamp': timezone.now().isoformat(),
                'file_size_bytes': file_size_bytes
            })
            
            cache.set(cache_key, daily_exports, timeout=86400)  # 24 hours
            
        except Exception as e:
            logger.error(f"Failed to track export usage: {str(e)}")
    
    @staticmethod
    def get_user_analytics(user, days=30):
        """Get comprehensive user analytics for specified period"""
        try:
            end_date = timezone.now().date()
            start_date = end_date - timedelta(days=days)
            
            # Get API usage stats
            from django.db import models
            
            api_usage = APIUsage.objects.filter(
                user=user,
                timestamp__date__gte=start_date,
                timestamp__date__lte=end_date
            )
            
            # Get monthly usage for the period
            monthly_usage = MonthlyUsage.objects.filter(
                user=user,
                month__gte=start_date.replace(day=1),
                month__lte=end_date.replace(day=1)
            )
            
            # Calculate analytics
            analytics = {
                'period': {
                    'start_date': start_date.isoformat(),
                    'end_date': end_date.isoformat(),
                    'days': days
                },
                'api_usage': {
                    'total_requests': api_usage.count(),
                    'avg_response_time': api_usage.aggregate(
                        avg_time=models.Avg('response_time_ms')
                    )['avg_time'] or 0,
                    'error_rate': api_usage.filter(
                        response_status__gte=400
                    ).count() / max(api_usage.count(), 1) * 100,
                    'most_used_endpoints': list(
                        api_usage.values('endpoint').annotate(
                            count=models.Count('endpoint')
                        ).order_by('-count')[:5]
                    )
                },
                'monthly_totals': {
                    'searches': sum(usage.search_count for usage in monthly_usage),
                    'api_calls': sum(usage.api_call_count for usage in monthly_usage),
                    'exports': sum(usage.export_count for usage in monthly_usage)
                },
                'subscription': {
                    'tier': user.profile.subscription_tier,
                    'active': user.profile.subscription_active,
                    'search_limit': user.profile.monthly_search_limit,
                    'api_limit': user.profile.monthly_api_limit
                }
            }
            
            return analytics
            
        except Exception as e:
            logger.error(f"Failed to get user analytics: {str(e)}")
            return None

class RateLimiter:
    """Rate limiting utilities using Redis cache"""
    
    @staticmethod
    def check_rate_limit(user, action='api_call', window_seconds=3600, max_requests=None):
        """
        Check if user has exceeded rate limit for specific action
        
        Args:
            user: Django User instance
            action: Type of action (api_call, search, export)
            window_seconds: Time window for rate limiting
            max_requests: Maximum requests in window (None = use tier limits)
        
        Returns:
            tuple: (allowed: bool, remaining: int, reset_time: int)
        """
        try:
            if user.is_anonymous:
                # Handle anonymous users with basic rate limiting
                if max_requests is None:
                    max_requests = 50  # Default for anonymous users
                
                # Use IP-based cache key for anonymous users
                from django.core.cache import cache
                import hashlib
                
                # Create a basic cache key - in production you'd want to use actual IP
                cache_key = f"rate_limit:anonymous:{action}:{int(time.time()) // window_seconds * window_seconds}"
                current_count = cache.get(cache_key, 0)
                
                if current_count >= max_requests:
                    reset_time = int(time.time()) // window_seconds * window_seconds + window_seconds
                    return False, 0, reset_time
                
                # Increment counter
                cache.set(cache_key, current_count + 1, timeout=window_seconds)
                remaining = max_requests - current_count - 1
                reset_time = int(time.time()) // window_seconds * window_seconds + window_seconds
                
                return True, remaining, reset_time
            
            profile = user.profile
            
            # Determine max requests based on tier if not provided
            if max_requests is None:
                if action == 'api_call':
                    # For API calls, use hourly rate limit (monthly limit / 30 days / 24 hours)
                    monthly_limit = profile.monthly_api_limit
                    if monthly_limit <= 0:  # No API access
                        return False, 0, int(time.time() + window_seconds)
                    max_requests = max(1, monthly_limit // (30 * 24))  # Hourly rate
                elif action == 'search':
                    # For searches, allow more frequent access
                    monthly_limit = profile.monthly_search_limit
                    if monthly_limit <= 0:  # Unlimited
                        return True, 999999, int(time.time() + window_seconds)
                    max_requests = max(10, monthly_limit // (30 * 24))  # Hourly rate
                else:
                    # Default rate limit
                    max_requests = 100 if profile.is_pro_user else 10
            
            # Create cache key
            window_start = int(time.time()) // window_seconds * window_seconds
            cache_key = f"rate_limit:{user.id}:{action}:{window_start}"
            
            # Get current request count
            current_count = cache.get(cache_key, 0)
            
            if current_count >= max_requests:
                remaining = 0
                reset_time = window_start + window_seconds
                return False, remaining, reset_time
            
            # Increment counter
            cache.set(cache_key, current_count + 1, timeout=window_seconds)
            
            remaining = max_requests - current_count - 1
            reset_time = window_start + window_seconds
            
            return True, remaining, reset_time
            
        except Exception as e:
            logger.error(f"Rate limit check failed: {str(e)}")
            # Allow request if rate limit check fails
            return True, 0, int(time.time() + window_seconds)
    
    @staticmethod
    def get_rate_limit_headers(user, action='api_call'):
        """Get rate limit headers for API responses"""
        allowed, remaining, reset_time = RateLimiter.check_rate_limit(
            user, action, window_seconds=3600
        )
        
        return {
            'X-RateLimit-Limit': str(remaining + (0 if allowed else 1)),
            'X-RateLimit-Remaining': str(remaining),
            'X-RateLimit-Reset': str(reset_time)
        }

class SubscriptionManager:
    """Subscription and billing utilities"""
    
    @staticmethod
    def check_subscription_status(user):
        """Check if user's subscription is active and valid"""
        try:
            if user.is_anonymous:
                return False, "Anonymous user"
            
            profile = user.profile
            
            if not profile.subscription_active:
                return False, "Subscription expired"
            
            if profile.has_exceeded_limits():
                return False, "Usage limits exceeded"
            
            return True, "Active"
            
        except Exception as e:
            logger.error(f"Subscription check failed: {str(e)}")
            return False, "System error"
    
    @staticmethod
    def get_upgrade_recommendation(user):
        """Recommend subscription upgrade based on usage patterns"""
        try:
            if user.is_anonymous:
                return None
            
            profile = user.profile
            current_usage = profile.get_monthly_usage()
            
            # If user is on free tier and approaching limits
            if profile.subscription_tier == 'free':
                search_percentage = profile.get_usage_percentage('search')
                
                if search_percentage >= 80:
                    return {
                        'recommended_tier': 'pro',
                        'reason': 'Approaching search limit',
                        'current_usage': search_percentage,
                        'benefits': ['Unlimited searches', 'API access', 'Priority support']
                    }
            
            # If user is on pro tier and approaching API limits
            elif profile.subscription_tier == 'pro':
                api_percentage = profile.get_usage_percentage('api')
                
                if api_percentage >= 80:
                    return {
                        'recommended_tier': 'enterprise',
                        'reason': 'Approaching API call limit',
                        'current_usage': api_percentage,
                        'benefits': ['10x more API calls', 'Dedicated support', 'Custom integrations']
                    }
            
            return None
            
        except Exception as e:
            logger.error(f"Upgrade recommendation failed: {str(e)}")
            return None
    
    @staticmethod
    def calculate_overage_charges(user, month=None):
        """Calculate overage charges for usage beyond tier limits"""
        try:
            if user.is_anonymous:
                return 0.0
            
            profile = user.profile
            
            if month:
                year, month_num = month.split('-')
                usage = profile.get_monthly_usage(int(year), int(month_num))
            else:
                usage = profile.get_monthly_usage()
            
            overage = 0.0
            
            # Free tier: charge for API calls (not allowed normally)
            if profile.subscription_tier == 'free':
                if usage.api_call_count > 0:
<<<<<<< HEAD
                    overage += usage.api_call_count * 0.01  # $0.01 per API call
            
            # Pro tier: charge for API calls over limit
            elif profile.subscription_tier == 'pro':
                if usage.api_call_count > profile.monthly_api_limit:
                    excess_calls = usage.api_call_count - profile.monthly_api_limit
                    overage += excess_calls * 0.001  # $0.001 per excess API call
            
            # Enterprise tier: rarely has overages, but could charge for excessive usage
            elif profile.subscription_tier == 'enterprise':
                if usage.api_call_count > profile.monthly_api_limit:
                    excess_calls = usage.api_call_count - profile.monthly_api_limit
                    overage += excess_calls * 0.0005  # $0.0005 per excess API call
=======
                    overage += usage.api_call_count * 0.05  # $0.05 per unauthorized API call
            
            # Starter tier: charge for API calls over 1,000 limit
            elif profile.subscription_tier == 'starter':
                if usage.api_call_count > profile.monthly_api_limit:
                    excess_calls = usage.api_call_count - profile.monthly_api_limit
                    overage += excess_calls * 0.02  # $0.02 per excess API call
            
            # Pro tier: charge for API calls over 5,000 limit
            elif profile.subscription_tier == 'pro':
                if usage.api_call_count > profile.monthly_api_limit:
                    excess_calls = usage.api_call_count - profile.monthly_api_limit
                    overage += excess_calls * 0.02  # $0.02 per excess API call
            
            # Enterprise tier: charge for API calls over 50,000 limit
            elif profile.subscription_tier == 'enterprise':
                if usage.api_call_count > profile.monthly_api_limit:
                    excess_calls = usage.api_call_count - profile.monthly_api_limit
                    overage += excess_calls * 0.01  # $0.01 per excess API call
>>>>>>> origin/main
            
            return round(overage, 2)
            
        except Exception as e:
            logger.error(f"Overage calculation failed: {str(e)}")
            return 0.0