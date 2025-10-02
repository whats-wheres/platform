"""
Supabase Database Client for Django

This module provides a Django-integrated client for interacting with
Supabase database tables, specifically user profiles and subscriptions.
"""

import logging
from datetime import datetime, date
from typing import Dict, List, Optional, Any
from decimal import Decimal

from django.conf import settings
from supabase import create_client, Client
from supabase.client import ClientOptions

logger = logging.getLogger(__name__)


class SupabaseClientError(Exception):
    """Base exception for Supabase client errors."""
    pass


class UserNotFoundError(SupabaseClientError):
    """Raised when a user is not found in the database."""
    pass


class SupabaseClient:
    """
    Django wrapper for Supabase client with user profile and subscription management.

    This class provides high-level methods for interacting with the custom
    tables created for WhatsWhere application.
    """

    def __init__(self):
        """Initialise Supabase client with Django settings."""
        self.url = getattr(settings, 'SUPABASE_URL', None)
        self.service_role_key = getattr(settings, 'SUPABASE_SERVICE_ROLE_KEY', None)

        if not self.url or not self.service_role_key:
            raise SupabaseClientError(
                "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be configured in Django settings"
            )

        # Use service role key for server-side operations
        self.client: Client = create_client(
            self.url,
            self.service_role_key,
            options=ClientOptions(
                auto_refresh_token=False,
                persist_session=False
            )
        )

    # ==========================================================================
    # USER PROFILE OPERATIONS
    # ==========================================================================

    def get_user_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get user profile by user ID.

        Args:
            user_id: Supabase user UUID

        Returns:
            User profile data or None if not found

        Raises:
            SupabaseClientError: If database operation fails
        """
        try:
            response = self.client.table('user_profiles').select('*').eq('id', user_id).execute()

            if response.data:
                return response.data[0]
            return None

        except Exception as e:
            logger.error(f"Error fetching user profile for {user_id}: {str(e)}")
            raise SupabaseClientError(f"Failed to fetch user profile: {str(e)}")

    def create_user_profile(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new user profile.

        Args:
            user_data: Dictionary containing user profile data

        Returns:
            Created user profile data

        Raises:
            SupabaseClientError: If creation fails
        """
        try:
            response = self.client.table('user_profiles').insert(user_data).execute()

            if response.data:
                return response.data[0]
            else:
                raise SupabaseClientError("Profile creation returned no data")

        except Exception as e:
            logger.error(f"Error creating user profile: {str(e)}")
            raise SupabaseClientError(f"Failed to create user profile: {str(e)}")

    def update_user_profile(self, user_id: str, update_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update user profile data.

        Args:
            user_id: Supabase user UUID
            update_data: Dictionary of fields to update

        Returns:
            Updated user profile data

        Raises:
            SupabaseClientError: If update fails
            UserNotFoundError: If user doesn't exist
        """
        try:
            # Remove None values to avoid overwriting with null
            clean_data = {k: v for k, v in update_data.items() if v is not None}

            response = self.client.table('user_profiles').update(clean_data).eq('id', user_id).execute()

            if response.data:
                return response.data[0]
            else:
                raise UserNotFoundError(f"User profile not found: {user_id}")

        except Exception as e:
            logger.error(f"Error updating user profile {user_id}: {str(e)}")
            if "not found" in str(e).lower():
                raise UserNotFoundError(f"User profile not found: {user_id}")
            raise SupabaseClientError(f"Failed to update user profile: {str(e)}")

    # ==========================================================================
    # SUBSCRIPTION OPERATIONS
    # ==========================================================================

    def get_user_subscription(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get active subscription for user.

        Args:
            user_id: Supabase user UUID

        Returns:
            Active subscription data or None
        """
        try:
            response = (self.client.table('subscriptions')
                       .select('*')
                       .eq('user_id', user_id)
                       .eq('status', 'active')
                       .order('created_at', desc=True)
                       .limit(1)
                       .execute())

            if response.data:
                return response.data[0]
            return None

        except Exception as e:
            logger.error(f"Error fetching subscription for {user_id}: {str(e)}")
            raise SupabaseClientError(f"Failed to fetch subscription: {str(e)}")

    def create_subscription(self, subscription_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new subscription.

        Args:
            subscription_data: Dictionary containing subscription data

        Returns:
            Created subscription data
        """
        try:
            response = self.client.table('subscriptions').insert(subscription_data).execute()

            if response.data:
                return response.data[0]
            else:
                raise SupabaseClientError("Subscription creation returned no data")

        except Exception as e:
            logger.error(f"Error creating subscription: {str(e)}")
            raise SupabaseClientError(f"Failed to create subscription: {str(e)}")

    def update_subscription(self, subscription_id: str, update_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update subscription data.

        Args:
            subscription_id: Subscription UUID
            update_data: Fields to update

        Returns:
            Updated subscription data
        """
        try:
            response = (self.client.table('subscriptions')
                       .update(update_data)
                       .eq('id', subscription_id)
                       .execute())

            if response.data:
                return response.data[0]
            else:
                raise SupabaseClientError(f"Subscription not found: {subscription_id}")

        except Exception as e:
            logger.error(f"Error updating subscription {subscription_id}: {str(e)}")
            raise SupabaseClientError(f"Failed to update subscription: {str(e)}")

    # ==========================================================================
    # USAGE TRACKING OPERATIONS
    # ==========================================================================

    def get_monthly_usage(self, user_id: str, month: date = None) -> Dict[str, Any]:
        """
        Get monthly usage for user.

        Args:
            user_id: Supabase user UUID
            month: Month to get usage for (defaults to current month)

        Returns:
            Usage statistics for the month
        """
        if month is None:
            month = date.today().replace(day=1)

        try:
            response = (self.client.table('monthly_usage')
                       .select('*')
                       .eq('user_id', user_id)
                       .eq('month', month.isoformat())
                       .execute())

            if response.data:
                return response.data[0]
            else:
                # Return empty usage if no record exists
                return {
                    'user_id': user_id,
                    'month': month.isoformat(),
                    'search_count': 0,
                    'api_call_count': 0,
                    'data_download_count': 0,
                    'data_download_size_mb': Decimal('0.0')
                }

        except Exception as e:
            logger.error(f"Error fetching monthly usage for {user_id}: {str(e)}")
            raise SupabaseClientError(f"Failed to fetch monthly usage: {str(e)}")

    def increment_usage(self, user_id: str, usage_type: str, amount: int = 1) -> Dict[str, Any]:
        """
        Increment usage counter for user.

        Args:
            user_id: Supabase user UUID
            usage_type: Type of usage ('search', 'api', 'download')
            amount: Amount to increment by (default 1)

        Returns:
            Updated usage record
        """
        current_month = date.today().replace(day=1)
        column_map = {
            'search': 'search_count',
            'api': 'api_call_count',
            'download': 'data_download_count'
        }

        if usage_type not in column_map:
            raise SupabaseClientError(f"Invalid usage type: {usage_type}")

        column = column_map[usage_type]

        try:
            # First try to update existing record
            response = (self.client.table('monthly_usage')
                       .update({column: f"{column} + {amount}"})
                       .eq('user_id', user_id)
                       .eq('month', current_month.isoformat())
                       .execute())

            if response.data:
                return response.data[0]

            # If no existing record, create one
            initial_data = {
                'user_id': user_id,
                'month': current_month.isoformat(),
                'search_count': 0,
                'api_call_count': 0,
                'data_download_count': 0,
                'data_download_size_mb': Decimal('0.0')
            }
            initial_data[column] = amount

            response = self.client.table('monthly_usage').insert(initial_data).execute()

            if response.data:
                return response.data[0]
            else:
                raise SupabaseClientError("Failed to create usage record")

        except Exception as e:
            logger.error(f"Error incrementing usage for {user_id}: {str(e)}")
            raise SupabaseClientError(f"Failed to increment usage: {str(e)}")

    def log_api_usage(self, usage_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Log detailed API usage.

        Args:
            usage_data: Dictionary containing API usage details

        Returns:
            Created API usage log entry
        """
        try:
            response = self.client.table('api_usage').insert(usage_data).execute()

            if response.data:
                return response.data[0]
            else:
                raise SupabaseClientError("API usage logging returned no data")

        except Exception as e:
            logger.error(f"Error logging API usage: {str(e)}")
            raise SupabaseClientError(f"Failed to log API usage: {str(e)}")

    # ==========================================================================
    # COMMUNICATION PREFERENCES
    # ==========================================================================

    def get_communication_preferences(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user communication preferences."""
        try:
            response = (self.client.table('communication_preferences')
                       .select('*')
                       .eq('user_id', user_id)
                       .execute())

            if response.data:
                return response.data[0]
            return None

        except Exception as e:
            logger.error(f"Error fetching communication preferences for {user_id}: {str(e)}")
            raise SupabaseClientError(f"Failed to fetch communication preferences: {str(e)}")

    def update_communication_preferences(self, user_id: str, preferences: Dict[str, Any]) -> Dict[str, Any]:
        """Update user communication preferences."""
        try:
            response = (self.client.table('communication_preferences')
                       .update(preferences)
                       .eq('user_id', user_id)
                       .execute())

            if response.data:
                return response.data[0]
            else:
                raise SupabaseClientError(f"Communication preferences not found for user: {user_id}")

        except Exception as e:
            logger.error(f"Error updating communication preferences for {user_id}: {str(e)}")
            raise SupabaseClientError(f"Failed to update communication preferences: {str(e)}")

    # ==========================================================================
    # AUDIT LOGGING
    # ==========================================================================

    def log_audit_event(self, event_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Log an audit event.

        Args:
            event_data: Dictionary containing audit event data

        Returns:
            Created audit log entry
        """
        try:
            response = self.client.table('audit_log').insert(event_data).execute()

            if response.data:
                return response.data[0]
            else:
                raise SupabaseClientError("Audit logging returned no data")

        except Exception as e:
            logger.error(f"Error logging audit event: {str(e)}")
            raise SupabaseClientError(f"Failed to log audit event: {str(e)}")

    # ==========================================================================
    # HELPER METHODS
    # ==========================================================================

    def check_user_limits(self, user_id: str) -> Dict[str, Any]:
        """
        Check if user has exceeded their usage limits.

        Args:
            user_id: Supabase user UUID

        Returns:
            Dictionary with limit check results
        """
        try:
            # Get subscription and usage
            subscription = self.get_user_subscription(user_id)
            usage = self.get_monthly_usage(user_id)

            if not subscription:
                # Default to free tier limits
                search_limit = 100
                api_limit = 0
            else:
                search_limit = subscription.get('monthly_search_limit', 100)
                api_limit = subscription.get('monthly_api_limit', 0)

            search_count = usage.get('search_count', 0)
            api_count = usage.get('api_call_count', 0)

            return {
                'search_exceeded': search_limit > 0 and search_count >= search_limit,
                'api_exceeded': api_limit > 0 and api_count >= api_limit,
                'search_percentage': min(100, (search_count / search_limit * 100)) if search_limit > 0 else 0,
                'api_percentage': min(100, (api_count / api_limit * 100)) if api_limit > 0 else 0,
                'limits': {
                    'search_limit': search_limit,
                    'api_limit': api_limit,
                    'search_used': search_count,
                    'api_used': api_count
                }
            }

        except Exception as e:
            logger.error(f"Error checking user limits for {user_id}: {str(e)}")
            raise SupabaseClientError(f"Failed to check user limits: {str(e)}")


# Global client instance
_client_instance = None


def get_supabase_client() -> SupabaseClient:
    """
    Get a singleton instance of the Supabase client.

    Returns:
        SupabaseClient instance
    """
    global _client_instance
    if _client_instance is None:
        _client_instance = SupabaseClient()
    return _client_instance