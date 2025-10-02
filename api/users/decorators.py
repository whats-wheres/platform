from functools import wraps
from django.http import JsonResponse
from django.contrib.auth.models import AnonymousUser
from rest_framework import status
from .utils import RateLimiter, SubscriptionManager
import logging

logger = logging.getLogger(__name__)

def require_subscription(allowed_tiers=None):
    """
    Decorator to require specific subscription tiers for view access
    
    Args:
<<<<<<< HEAD
        allowed_tiers: List of allowed tiers ['free', 'pro', 'enterprise']
                      If None, allows any active subscription
    """
    if allowed_tiers is None:
        allowed_tiers = ['free', 'pro', 'enterprise']
=======
        allowed_tiers: List of allowed tiers ['free', 'starter', 'pro', 'enterprise']
                      If None, allows any active subscription
    """
    if allowed_tiers is None:
        allowed_tiers = ['free', 'starter', 'pro', 'enterprise']
>>>>>>> origin/main
    
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if isinstance(request.user, AnonymousUser):
                return JsonResponse({
                    'error': 'Authentication required',
                    'message': 'Please log in to access this feature'
                }, status=status.HTTP_401_UNAUTHORIZED)
            
            profile = request.user.profile
            
            # Check if subscription is active
            is_active, message = SubscriptionManager.check_subscription_status(request.user)
            if not is_active:
                return JsonResponse({
                    'error': 'Subscription required',
                    'message': message,
                    'current_tier': profile.subscription_tier,
                    'upgrade_url': '/pricing'
                }, status=status.HTTP_402_PAYMENT_REQUIRED)
            
            # Check if user's tier is allowed
            if profile.subscription_tier not in allowed_tiers:
                return JsonResponse({
                    'error': 'Insufficient subscription tier',
                    'message': f'This feature requires {" or ".join(allowed_tiers)} subscription',
                    'current_tier': profile.subscription_tier,
                    'upgrade_url': '/pricing'
                }, status=status.HTTP_403_FORBIDDEN)
            
            return view_func(request, *args, **kwargs)
        
        return wrapper
    return decorator

def rate_limit(action='api_call', max_requests=None, window_seconds=3600):
    """
    Decorator to apply rate limiting to views
    
    Args:
        action: Type of action being rate limited
        max_requests: Maximum requests in window (None = use tier limits)
        window_seconds: Time window in seconds (default: 1 hour)
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if isinstance(request.user, AnonymousUser):
                # Apply stricter rate limits for anonymous users
                allowed, remaining, reset_time = RateLimiter.check_rate_limit(
                    request.user, 
                    action='anonymous', 
                    window_seconds=window_seconds,
                    max_requests=10  # Very limited for anonymous
                )
            else:
                allowed, remaining, reset_time = RateLimiter.check_rate_limit(
                    request.user, 
                    action=action,
                    window_seconds=window_seconds,
                    max_requests=max_requests
                )
            
            if not allowed:
                response = JsonResponse({
                    'error': 'Rate limit exceeded',
                    'message': f'Too many {action} requests. Please try again later.',
                    'retry_after': reset_time
                }, status=status.HTTP_429_TOO_MANY_REQUESTS)
                
                # Add rate limit headers
                response['X-RateLimit-Limit'] = str(max_requests or 0)
                response['X-RateLimit-Remaining'] = str(remaining)
                response['X-RateLimit-Reset'] = str(reset_time)
                response['Retry-After'] = str(reset_time)
                
                return response
            
            # Execute the view
            response = view_func(request, *args, **kwargs)
            
            # Add rate limit headers to successful responses
            if hasattr(response, 'data') or hasattr(response, 'content'):
                headers = RateLimiter.get_rate_limit_headers(request.user, action)
                for header, value in headers.items():
                    response[header] = value
            
            return response
        
        return wrapper
    return decorator

def track_usage(usage_type='api_call'):
    """
    Decorator to automatically track usage for views
    
    Args:
        usage_type: Type of usage to track ('search', 'export', 'api_call')
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            from .utils import UsageTracker
            
            # Execute the view first
            response = view_func(request, *args, **kwargs)
            
            # Track usage after successful execution
            if (hasattr(response, 'status_code') and 
                200 <= response.status_code < 300 and 
                not isinstance(request.user, AnonymousUser)):
                
                try:
                    if usage_type == 'search':
                        # Extract search query from request
                        search_query = request.GET.get('q', '') or request.data.get('query', '')
                        result_count = 0
                        
                        # Try to extract result count from response
                        if hasattr(response, 'data') and isinstance(response.data, dict):
                            if 'count' in response.data:
                                result_count = response.data['count']
                            elif 'results' in response.data:
                                result_count = len(response.data['results'])
                        
                        UsageTracker.track_search(
                            request.user, 
                            search_query, 
                            result_count
                        )
                    
                    elif usage_type == 'export':
                        # Extract export details from request
                        dataset_id = kwargs.get('pk') or request.data.get('dataset_id')
                        export_format = request.GET.get('format', 'json')
                        
                        UsageTracker.track_export(
                            request.user,
                            dataset_id,
                            export_format
                        )
                
                except Exception as e:
                    logger.error(f"Usage tracking failed: {str(e)}")
                    # Don't fail the request if tracking fails
            
            return response
        
        return wrapper
    return decorator

def require_api_access(view_func):
<<<<<<< HEAD
    """Decorator to require API access (Pro or Enterprise tier)"""
=======
    """Decorator to require API access (Starter, Pro or Enterprise tier)"""
>>>>>>> origin/main
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if isinstance(request.user, AnonymousUser):
            return JsonResponse({
                'error': 'Authentication required',
                'message': 'API access requires authentication'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        profile = request.user.profile
        
        if not profile.has_api_access:
            return JsonResponse({
                'error': 'API access not available',
<<<<<<< HEAD
                'message': 'API access requires Pro or Enterprise subscription',
=======
                'message': 'API access requires Starter, Pro or Enterprise subscription',
>>>>>>> origin/main
                'current_tier': profile.subscription_tier,
                'upgrade_url': '/pricing'
            }, status=status.HTTP_403_FORBIDDEN)
        
        return view_func(request, *args, **kwargs)
    
    return wrapper

def require_email_verification(view_func):
    """Decorator to require email verification"""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if isinstance(request.user, AnonymousUser):
            return JsonResponse({
                'error': 'Authentication required'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        profile = request.user.profile
        
        if not profile.email_verified:
            return JsonResponse({
                'error': 'Email verification required',
                'message': 'Please verify your email address to access this feature',
                'verification_url': '/verify-email'
            }, status=status.HTTP_403_FORBIDDEN)
        
        return view_func(request, *args, **kwargs)
    
    return wrapper

def log_api_access(view_func):
    """Decorator to log API access for security monitoring"""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        import time
        start_time = time.time()
        
        # Get client info
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip_address = x_forwarded_for.split(',')[0]
        else:
            ip_address = request.META.get('REMOTE_ADDR', '127.0.0.1')
        
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        # Execute view
        response = view_func(request, *args, **kwargs)
        
        # Calculate response time
        response_time = int((time.time() - start_time) * 1000)
        
        # Log access
        user_info = f"User: {request.user.username}" if not isinstance(request.user, AnonymousUser) else "Anonymous"
        logger.info(
            f"API Access - {user_info} - {request.method} {request.path} - "
            f"Status: {getattr(response, 'status_code', 'Unknown')} - "
            f"Time: {response_time}ms - IP: {ip_address} - UA: {user_agent[:100]}"
        )
        
        return response
    
    return wrapper