import time
import logging
from django.utils.deprecation import MiddlewareMixin
from django.http import JsonResponse
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone
from .models import APIUsage, UserProfile
from .utils import RateLimiter, SubscriptionManager

logger = logging.getLogger(__name__)

class APIUsageTrackingMiddleware(MiddlewareMixin):
    """Enhanced middleware to track API usage with analytics"""
    
    def __init__(self, get_response):
        self.get_response = get_response
        super().__init__(get_response)
    
    def process_request(self, request):
        """Store request start time and metadata"""
        request.start_time = time.time()
        request.tracking_enabled = request.path.startswith('/api/')
        return None
    
    def process_response(self, request, response):
        """Track API usage with enhanced analytics"""
        
        # Only track API endpoints
        if not getattr(request, 'tracking_enabled', False):
            return response
        
        # Skip tracking for specific endpoints to avoid loops
        skip_endpoints = [
            '/api/users/login/',
            '/api/users/register/',
            '/api/users/token/refresh/',
            '/api/users/verify-email/',
            '/health/'
        ]
        
        if any(request.path.startswith(endpoint) for endpoint in skip_endpoints):
            return response
        
        try:
            # Calculate response time
            response_time_ms = int((time.time() - getattr(request, 'start_time', time.time())) * 1000)
            
            # Get client information
            x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
            if x_forwarded_for:
                ip_address = x_forwarded_for.split(',')[0].strip()
            else:
                ip_address = request.META.get('REMOTE_ADDR', '127.0.0.1')
            
            # Extract and sanitize query parameters
            query_params = dict(request.GET.items())
            if len(str(query_params)) > 1000:
                query_params = {
                    'truncated': True,
                    'original_size': len(str(query_params)),
                    'sample_keys': list(query_params.keys())[:5]
                }
            
            # Track for authenticated users
            if not isinstance(request.user, AnonymousUser):
                # Create detailed usage record
                APIUsage.objects.create(
                    user=request.user,
                    endpoint=request.path,
                    request_method=request.method,
                    response_status=response.status_code,
                    query_parameters=query_params,
                    ip_address=ip_address,
                    response_time_ms=response_time_ms
                )
                
                # Update monthly counters
                if hasattr(request.user, 'profile'):
                    profile = request.user.profile
                    monthly_usage = profile.get_monthly_usage()
                    monthly_usage.increment_api_call()
                    
                    # Add usage analytics headers
                    usage_percentage = profile.get_usage_percentage('api')
                    response['X-Usage-Percentage'] = f"{usage_percentage:.1f}%"
                    response['X-Subscription-Tier'] = profile.subscription_tier
                    
                    logger.debug(f"API usage tracked: {request.user.username} - {request.path} - {response_time_ms}ms")
            
            # Track anonymous usage for security monitoring
            else:
                # Log anonymous access for security analysis
                logger.info(f"Anonymous API access: {request.method} {request.path} - {ip_address} - {response_time_ms}ms")
            
            # Add performance headers
            response['X-Response-Time'] = f"{response_time_ms}ms"
            
        except Exception as e:
            logger.error(f"Failed to track API usage: {str(e)}")
            # Don't break the response if tracking fails
        
        return response

class RateLimitMiddleware(MiddlewareMixin):
    """Enhanced middleware to enforce intelligent rate limiting"""
    
    def __init__(self, get_response):
        self.get_response = get_response
        super().__init__(get_response)
    
    def process_request(self, request):
        """Check rate limits and subscription status before processing request"""
        
        # Only check API endpoints
        if not request.path.startswith('/api/'):
            return None
        
        # Skip rate limiting for authentication endpoints only
        skip_endpoints = [
            '/api/users/login/',
            '/api/users/register/',
            '/api/users/token/refresh/',
            '/api/users/verify-email/',
            '/api/users/password-reset/request/',
            '/api/users/password-reset/',
            '/health/'
        ]
        
        if any(request.path.startswith(endpoint) for endpoint in skip_endpoints):
            return None
        
        try:
            # Handle anonymous users with different limits for different endpoints
            if isinstance(request.user, AnonymousUser):
                # More permissive limits for browsing endpoints
                if (request.path.startswith('/api/datasets/') or 
<<<<<<< HEAD
                    request.path.startswith('/api/billing/products')):
                    max_requests = 100  # Allow reasonable browsing
                    action = 'anonymous_browse'
                    message = 'Too many search requests. Please register for unlimited access.'
                else:
                    max_requests = 20  # More restrictive for other endpoints
=======
                    request.path.startswith('/api/billing/products') or
                    request.path.startswith('/api/os/')):
                    max_requests = 100000  # Allow extensive browsing for development
                    action = 'anonymous_browse'
                    message = 'Too many search requests. Please register for unlimited access.'
                else:
                    max_requests = 50000  # Relaxed for development - other endpoints
>>>>>>> origin/main
                    action = 'anonymous_api'
                    message = 'API access limited for anonymous users. Please register for full access.'
                
                allowed, remaining, reset_time = RateLimiter.check_rate_limit(
                    request.user,
                    action=action,
                    window_seconds=3600,
                    max_requests=max_requests
                )
                
                if not allowed:
<<<<<<< HEAD
                    logger.warning(f"Anonymous rate limit exceeded: {request.META.get('REMOTE_ADDR')} - {request.path}")
=======
                    logger.warning(f"Anonymous rate limit exceeded: {request.META.get('REMOTE_ADDR')} - {request.path} - Action: {action} - Max: {max_requests}")
>>>>>>> origin/main
                    
                    response = JsonResponse({
                        'error': 'Rate limit exceeded',
                        'message': message,
                        'register_url': '/register',
                        'retry_after': reset_time
                    }, status=429)
<<<<<<< HEAD
                    
                    response['X-RateLimit-Limit'] = str(max_requests)
                    response['X-RateLimit-Remaining'] = '0'
                    response['X-RateLimit-Reset'] = str(reset_time)
                    response['Retry-After'] = str(reset_time)
                    
                    return response
                
                return None
            
=======
                else:
                    logger.debug(f"Anonymous rate limit OK: {request.path} - Action: {action} - Remaining: {remaining}")
                
                return None
            
            # Skip rate limiting for admin/staff users
            if request.user.is_staff or request.user.is_superuser:
                logger.debug(f"Rate limiting skipped for admin user: {request.user.username}")
                return None

>>>>>>> origin/main
            # Authenticated user checks
            profile = request.user.profile
            
            # Check subscription status first
            is_active, status_message = SubscriptionManager.check_subscription_status(request.user)
            if not is_active:
                logger.warning(f"Subscription check failed for user {request.user.username}: {status_message}")
                
                if "expired" in status_message.lower():
                    return JsonResponse({
                        'error': 'Subscription expired',
                        'message': 'Your subscription has expired. Please renew to continue using the API.',
                        'current_tier': profile.subscription_tier,
                        'renewal_url': '/billing'
                    }, status=402)  # HTTP 402 Payment Required
                
                elif "exceeded" in status_message.lower():
                    return JsonResponse({
                        'error': 'Usage limit exceeded',
                        'message': f'You have exceeded your {profile.subscription_tier} tier limits for this month.',
                        'current_tier': profile.subscription_tier,
                        'upgrade_url': '/pricing',
                        'usage_stats_url': '/dashboard/usage'
                    }, status=429)  # HTTP 429 Too Many Requests
            
            # Apply tier-based rate limiting
            action_type = self._determine_action_type(request)
            allowed, remaining, reset_time = RateLimiter.check_rate_limit(
                request.user,
                action=action_type,
                window_seconds=3600  # 1 hour window
            )
            
            if not allowed:
                logger.warning(f"Rate limit exceeded for user {request.user.username} - Action: {action_type}")
                
                response = JsonResponse({
                    'error': 'Rate limit exceeded',
                    'message': f'You have exceeded the hourly rate limit for {action_type} requests.',
                    'current_tier': profile.subscription_tier,
                    'upgrade_url': '/pricing',
                    'retry_after': reset_time
                }, status=429)
                
                # Add rate limit headers
                rate_headers = RateLimiter.get_rate_limit_headers(request.user, action_type)
                for header, value in rate_headers.items():
                    response[header] = value
                response['Retry-After'] = str(reset_time)
                
                return response
        
        except Exception as e:
            logger.error(f"Rate limit check failed: {str(e)}")
            # Allow request to continue if rate limiting fails
        
        return None
    
    def _determine_action_type(self, request):
        """Determine the type of action for rate limiting"""
        path = request.path.lower()
        
        if 'search' in path or 'query' in path:
            return 'search'
        elif 'export' in path or 'download' in path:
            return 'export'
        else:
            return 'api_call'

class APIKeyAuthenticationMiddleware(MiddlewareMixin):
    """Middleware to authenticate users via API key in headers"""
    
    def __init__(self, get_response):
        self.get_response = get_response
        super().__init__(get_response)
    
    def process_request(self, request):
        """Check for API key authentication"""
        
        # Only check API endpoints
        if not request.path.startswith('/api/'):
            return None
        
        # Skip if user is already authenticated
        if not isinstance(request.user, AnonymousUser):
            return None
        
        # Look for API key in headers
        api_key = request.META.get('HTTP_X_API_KEY') or request.META.get('HTTP_AUTHORIZATION', '').replace('Bearer ', '')
        
        if not api_key:
            return None
        
        try:
            # Find user by API key
            profile = UserProfile.objects.select_related('user').get(api_key=api_key)
            
            # Check if user is active and email verified
            if profile.user.is_active and profile.email_verified:
                request.user = profile.user
                logger.debug(f"API key authentication successful: {profile.user.username}")
            else:
                logger.warning(f"API key authentication failed - inactive user: {profile.user.username}")
        
        except UserProfile.DoesNotExist:
            logger.warning(f"Invalid API key attempted: {api_key[:10]}...")
        except Exception as e:
            logger.error(f"API key authentication error: {str(e)}")
        
        return None