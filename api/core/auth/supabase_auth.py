"""
Supabase JWT Authentication for Django REST Framework

This module provides authentication classes that validate Supabase JWT tokens
and integrate with Django's authentication system.
"""

import logging
from datetime import datetime
from typing import Optional, Tuple, Union

import jwt
from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.utils.translation import gettext_lazy as _
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication
from rest_framework.request import Request

logger = logging.getLogger(__name__)


class SupabaseUser:
    """
    Represents a Supabase authenticated user.

    This class provides a Django-compatible user interface while storing
    Supabase-specific user information from JWT tokens.
    """

    def __init__(self, user_id: str, email: str, payload: dict):
        self.id = user_id
        self.pk = user_id  # Django compatibility
        self.email = email
        self.username = email  # Use email as username
        self.is_authenticated = True
        self.is_anonymous = False
        self.is_active = True
        self.is_staff = False
        self.is_superuser = False

        # Store full JWT payload for additional claims
        self.jwt_payload = payload

        # Extract common fields from payload
        self.full_name = payload.get('user_metadata', {}).get('full_name', '')
        self.first_name = self.full_name.split(' ')[0] if self.full_name else ''
        self.last_name = ' '.join(self.full_name.split(' ')[1:]) if len(self.full_name.split(' ')) > 1 else ''

        # Supabase specific fields
        self.aud = payload.get('aud', '')
        self.role = payload.get('role', '')
        self.session_id = payload.get('session_id', '')

        # Email verification status
        self.email_confirmed_at = payload.get('email_confirmed_at')
        self.is_email_verified = bool(self.email_confirmed_at)

        # Timestamps
        self.iat = payload.get('iat')  # Issued at
        self.exp = payload.get('exp')  # Expires at

    def __str__(self):
        return self.email

    def __repr__(self):
        return f"<SupabaseUser: {self.email}>"

    def get_full_name(self) -> str:
        """Return the user's full name."""
        return self.full_name

    def get_short_name(self) -> str:
        """Return the user's short name (first name)."""
        return self.first_name

    def has_perm(self, perm: str, obj=None) -> bool:
        """Return True if user has the specified permission."""
        return False  # Override in subclass if needed

    def has_module_perms(self, package_name: str) -> bool:
        """Return True if user has permissions in the given package."""
        return False  # Override in subclass if needed

    @property
    def is_email_confirmed(self) -> bool:
        """Check if user's email is confirmed."""
        return self.is_email_verified


class SupabaseJWTAuthentication(BaseAuthentication):
    """
    Authentication class that validates Supabase JWT tokens.

    This class extracts JWT tokens from the Authorization header,
    validates them against Supabase's signing secret, and returns
    a SupabaseUser instance.
    """

    keyword = 'Bearer'
    model = None

    def authenticate(self, request: Request) -> Optional[Tuple[SupabaseUser, str]]:
        """
        Authenticate the request and return a two-tuple of (user, token).

        Returns None if authentication fails or no token is provided.
        """
        auth_header = self.get_authorization_header(request)
        if not auth_header:
            return None

        token = self.get_token_from_header(auth_header)
        if not token:
            return None

        try:
            user = self.authenticate_credentials(token)
            return (user, token)
        except exceptions.AuthenticationFailed:
            return None

    def authenticate_header(self, request: Request) -> str:
        """
        Return a string to be used as the value of the WWW-Authenticate
        header in a 401 Unauthenticated response.
        """
        return f'{self.keyword} realm="api"'

    def get_authorization_header(self, request: Request) -> Optional[bytes]:
        """Extract the authorization header from the request."""
        auth = request.META.get('HTTP_AUTHORIZATION')
        if isinstance(auth, str):
            auth = auth.encode('iso-8859-1')
        return auth

    def get_token_from_header(self, auth_header: bytes) -> Optional[str]:
        """Extract the JWT token from the authorization header."""
        try:
            auth_parts = auth_header.decode('utf-8').split()
        except UnicodeDecodeError:
            msg = _('Invalid token header. Token string should not contain invalid characters.')
            raise exceptions.AuthenticationFailed(msg)

        if not auth_parts or auth_parts[0].lower() != self.keyword.lower():
            return None

        if len(auth_parts) == 1:
            msg = _('Invalid token header. No credentials provided.')
            raise exceptions.AuthenticationFailed(msg)
        elif len(auth_parts) > 2:
            msg = _('Invalid token header. Token string should not contain spaces.')
            raise exceptions.AuthenticationFailed(msg)

        return auth_parts[1]

    def authenticate_credentials(self, token: str) -> SupabaseUser:
        """
        Authenticate the JWT token and return a SupabaseUser instance.

        Raises:
            AuthenticationFailed: If token is invalid or expired.
        """
        try:
            # Decode and validate JWT token
            payload = jwt.decode(
                token,
                self.get_jwt_secret(),
                algorithms=['HS256'],
                audience='authenticated'
            )

            # Extract user information
            user_id = payload.get('sub')
            email = payload.get('email')

            if not user_id:
                raise exceptions.AuthenticationFailed(_('Token does not contain user ID.'))

            if not email:
                raise exceptions.AuthenticationFailed(_('Token does not contain email.'))

            # Check token expiration
            exp = payload.get('exp')
            if exp and datetime.utcfromtimestamp(exp) < datetime.utcnow():
                raise exceptions.AuthenticationFailed(_('Token has expired.'))

            # Check email confirmation if required
            if getattr(settings, 'SUPABASE_REQUIRE_EMAIL_CONFIRMATION', True):
                if not payload.get('email_confirmed_at'):
                    raise exceptions.AuthenticationFailed(_('Email address not confirmed.'))

            # Create and return SupabaseUser
            user = SupabaseUser(user_id, email, payload)

            # Log successful authentication (optional)
            if getattr(settings, 'SUPABASE_LOG_AUTHENTICATION', False):
                logger.info(f"Supabase authentication successful for user: {email}")

            return user

        except jwt.ExpiredSignatureError:
            raise exceptions.AuthenticationFailed(_('Token has expired.'))
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid JWT token: {str(e)}")
            raise exceptions.AuthenticationFailed(_('Invalid token.'))
        except Exception as e:
            logger.error(f"Authentication error: {str(e)}")
            raise exceptions.AuthenticationFailed(_('Authentication failed.'))

    def get_jwt_secret(self) -> str:
        """Get the JWT secret from settings."""
        jwt_secret = getattr(settings, 'SUPABASE_JWT_SECRET', None)
        if not jwt_secret:
            raise exceptions.AuthenticationFailed(
                _('SUPABASE_JWT_SECRET not configured in settings.')
            )
        return jwt_secret


class SupabaseAPIKeyAuthentication(BaseAuthentication):
    """
    Authentication class for API key-based authentication.

    This provides an alternative authentication method using API keys
    stored in the user_profiles table for server-to-server communication.
    """

    keyword = 'ApiKey'

    def authenticate(self, request: Request) -> Optional[Tuple[SupabaseUser, str]]:
        """
        Authenticate using API key in the Authorization header.

        Expected format: Authorization: ApiKey gis_xxxxxxxxxxxxxxxxxxxx
        """
        auth_header = self.get_authorization_header(request)
        if not auth_header:
            return None

        api_key = self.get_api_key_from_header(auth_header)
        if not api_key:
            return None

        try:
            user = self.authenticate_api_key(api_key)
            return (user, api_key)
        except exceptions.AuthenticationFailed:
            return None

    def authenticate_header(self, request: Request) -> str:
        """Return WWW-Authenticate header value."""
        return f'{self.keyword} realm="api"'

    def get_authorization_header(self, request: Request) -> Optional[bytes]:
        """Extract authorization header."""
        auth = request.META.get('HTTP_AUTHORIZATION')
        if isinstance(auth, str):
            auth = auth.encode('iso-8859-1')
        return auth

    def get_api_key_from_header(self, auth_header: bytes) -> Optional[str]:
        """Extract API key from authorization header."""
        try:
            auth_parts = auth_header.decode('utf-8').split()
        except UnicodeDecodeError:
            return None

        if not auth_parts or auth_parts[0].lower() != self.keyword.lower():
            return None

        if len(auth_parts) != 2:
            return None

        return auth_parts[1]

    def authenticate_api_key(self, api_key: str) -> SupabaseUser:
        """
        Authenticate using API key by checking Supabase database.

        Note: This would require a database query to Supabase.
        For now, this is a placeholder that would need to be implemented
        with actual Supabase client queries.
        """
        # TODO: Implement API key validation against Supabase database
        # This would involve querying the user_profiles table for the API key
        # and returning the associated user information.

        raise exceptions.AuthenticationFailed(_('API key authentication not yet implemented.'))


# Convenience function to get current user from request
def get_current_user(request: Request) -> Union[SupabaseUser, AnonymousUser]:
    """
    Get the current authenticated user from the request.

    Returns SupabaseUser if authenticated, AnonymousUser otherwise.
    """
    if hasattr(request, 'user') and isinstance(request.user, SupabaseUser):
        return request.user
    return AnonymousUser()


# Decorator for views that require Supabase authentication
def supabase_required(view_func):
    """
    Decorator that ensures the user is authenticated via Supabase.

    Usage:
        @supabase_required
        def my_view(request):
            # request.user will be a SupabaseUser instance
            pass
    """
    def wrapper(request, *args, **kwargs):
        user = get_current_user(request)
        if not isinstance(user, SupabaseUser):
            raise exceptions.NotAuthenticated(_('Supabase authentication required.'))
        return view_func(request, *args, **kwargs)
    return wrapper