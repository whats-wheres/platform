"""
Supabase authentication module for Django integration.

This module provides:
- JWT authentication classes for DRF
- Supabase client wrapper for database operations
- Views for user profile and subscription management
- URL routing for authentication endpoints
"""

from .supabase_auth import (
    SupabaseUser,
    SupabaseJWTAuthentication,
    SupabaseAPIKeyAuthentication,
    get_current_user,
    supabase_required
)

from .supabase_client import (
    SupabaseClient,
    SupabaseClientError,
    UserNotFoundError,
    get_supabase_client
)

__all__ = [
    'SupabaseUser',
    'SupabaseJWTAuthentication',
    'SupabaseAPIKeyAuthentication',
    'get_current_user',
    'supabase_required',
    'SupabaseClient',
    'SupabaseClientError',
    'UserNotFoundError',
    'get_supabase_client'
]