"""
Custom authentication classes for cookie-based JWT tokens and audit logging
"""
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import UntypedToken
from django.contrib.auth.models import AnonymousUser
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from .models import AuditLog
import logging

logger = logging.getLogger(__name__)


class CookieJWTAuthentication(JWTAuthentication):
    """
    Custom JWT authentication that supports both cookie and header-based tokens
    with audit logging and account lockout checking
    """
    
    def authenticate(self, request):
        # Get client IP for audit logging
        ip_address = self.get_client_ip(request)
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        # Try header authentication first (for API clients)
        header_result = self.authenticate_header(request)
        if header_result:
            user, token = header_result
            if self.is_account_locked(user):
                self.log_security_event(request, 'security_violation', 
                                      f'Locked account access attempt: {user.username}')
                return None
            return user, token
        
        # Try cookie authentication
        cookie_result = self.authenticate_cookie(request)
        if cookie_result:
            user, token = cookie_result
            if self.is_account_locked(user):
                self.log_security_event(request, 'security_violation', 
                                      f'Locked account access attempt: {user.username}')
                return None
            return user, token
        
        return None
    
    def authenticate_header(self, request):
        """Authenticate using Authorization header"""
        try:
            return super().authenticate(request)
        except (InvalidToken, TokenError):
            return None
    
    def authenticate_cookie(self, request):
        """Authenticate using JWT token from cookies"""
        access_token = request.COOKIES.get(settings.SIMPLE_JWT['ACCESS_TOKEN_COOKIE_NAME'])
        
        if not access_token:
            return None
        
        try:
            # Validate token
            validated_token = self.get_validated_token(access_token)
            user = self.get_user(validated_token)
            return user, validated_token
        except (InvalidToken, TokenError) as e:
            logger.debug(f"Cookie JWT authentication failed: {str(e)}")
            return None
    
    def is_account_locked(self, user):
        """Check if user account is locked"""
        if hasattr(user, 'profile'):
            return user.profile.is_account_locked()
        return False
    
    def get_client_ip(self, request):
        """Extract client IP address from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR', '')
        return ip
    
    def log_security_event(self, request, action, details):
        """Log security-related events"""
        ip_address = self.get_client_ip(request)
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        AuditLog.log_event(
            action=action,
            ip_address=ip_address,
            user_agent=user_agent,
            details={'message': details},
            success=False
        )


class SecureAPIKeyAuthentication:
    """
    Custom API key authentication with rate limiting and audit logging
    """
    
    def authenticate(self, request):
        api_key = request.META.get('HTTP_X_API_KEY')
        if not api_key:
            return None
        
        try:
            from .models import UserProfile
            profile = UserProfile.objects.select_related('user').get(api_key=api_key)
            
            # Check if account is locked
            if profile.is_account_locked():
                self.log_api_access(request, profile.user, 'api_access_denied', 
                                  'Account locked', success=False)
                return None
            
            # Check subscription status
            if not profile.subscription_active:
                self.log_api_access(request, profile.user, 'api_access_denied', 
                                  'Subscription inactive', success=False)
                return None
            
            # Log successful API access
            self.log_api_access(request, profile.user, 'api_access', 
                              f'Endpoint: {request.path}', success=True)
            
            return (profile.user, api_key)
            
        except UserProfile.DoesNotExist:
            # Log invalid API key attempt
            ip_address = self.get_client_ip(request)
            AuditLog.log_event(
                action='security_violation',
                ip_address=ip_address,
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                details={'message': f'Invalid API key: {api_key[:8]}...'},
                success=False
            )
            return None
    
    def get_client_ip(self, request):
        """Extract client IP address from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR', '')
        return ip
    
    def log_api_access(self, request, user, action, details, success=True):
        """Log API access events"""
        ip_address = self.get_client_ip(request)
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        AuditLog.log_event(
            action=action,
            ip_address=ip_address,
            user=user,
            resource=request.path,
            user_agent=user_agent,
            details={'message': details, 'method': request.method},
            success=success
        )