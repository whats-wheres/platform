"""
Django views for Supabase integration

This module provides Django REST Framework views for managing user profiles,
subscriptions, and other user-related operations with Supabase backend.
"""

import logging
from datetime import datetime, date
from typing import Dict, Any

from django.conf import settings
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .supabase_auth import SupabaseJWTAuthentication, SupabaseUser
from .supabase_client import get_supabase_client, SupabaseClientError, UserNotFoundError

logger = logging.getLogger(__name__)


class SupabaseBaseView(APIView):
    """
    Base view for Supabase-authenticated endpoints.
    """
    authentication_classes = [SupabaseJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get_supabase_user(self) -> SupabaseUser:
        """Get the authenticated Supabase user."""
        user = self.request.user
        if not isinstance(user, SupabaseUser):
            raise Exception("User is not authenticated via Supabase")
        return user

    def handle_exception(self, exc):
        """Handle exceptions with proper error responses."""
        if isinstance(exc, SupabaseClientError):
            return Response(
                {'error': str(exc)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        elif isinstance(exc, UserNotFoundError):
            return Response(
                {'error': str(exc)},
                status=status.HTTP_404_NOT_FOUND
            )
        return super().handle_exception(exc)


class UserProfileView(SupabaseBaseView):
    """
    Manage user profiles stored in Supabase.

    GET: Retrieve user's profile
    PUT/PATCH: Update user's profile
    """

    def get(self, request: Request) -> Response:
        """Get current user's profile."""
        try:
            user = self.get_supabase_user()
            client = get_supabase_client()

            profile = client.get_user_profile(user.id)
            if not profile:
                return Response(
                    {'error': 'Profile not found'},
                    status=status.HTTP_404_NOT_FOUND
                )

            return Response(profile)

        except SupabaseClientError as e:
            logger.error(f"Error fetching profile for {user.id}: {str(e)}")
            return Response(
                {'error': 'Failed to fetch profile'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def put(self, request: Request) -> Response:
        """Update user's profile (full update)."""
        return self._update_profile(request, partial=False)

    def patch(self, request: Request) -> Response:
        """Update user's profile (partial update)."""
        return self._update_profile(request, partial=True)

    def _update_profile(self, request: Request, partial: bool = True) -> Response:
        """Handle profile updates."""
        try:
            user = self.get_supabase_user()
            client = get_supabase_client()

            # Define allowed fields for security
            allowed_fields = {
                'full_name', 'organisation', 'job_title', 'industry', 'company_size',
                'language', 'country', 'currency', 'date_format', 'theme_preference',
                'default_search_radius', 'preferred_data_formats', 'saved_searches',
                'workspace_settings', 'marketing_consent', 'analytics_enabled',
                'performance_tracking'
            }

            # Filter update data to only allowed fields
            update_data = {
                k: v for k, v in request.data.items()
                if k in allowed_fields
            }

            if not update_data:
                return Response(
                    {'error': 'No valid fields to update'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Update profile
            updated_profile = client.update_user_profile(user.id, update_data)

            # Log the update
            client.log_audit_event({
                'user_id': user.id,
                'action': 'profile_update',
                'resource': 'user_profile',
                'ip_address': self.get_client_ip(request),
                'details': {'updated_fields': list(update_data.keys())},
                'success': True
            })

            return Response(updated_profile)

        except UserNotFoundError:
            return Response(
                {'error': 'Profile not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except SupabaseClientError as e:
            logger.error(f"Error updating profile for {user.id}: {str(e)}")
            return Response(
                {'error': 'Failed to update profile'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def get_client_ip(self, request: Request) -> str:
        """Extract client IP from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip or '127.0.0.1'


class UserSubscriptionView(SupabaseBaseView):
    """
    Manage user subscriptions.

    GET: Retrieve current subscription
    """

    def get(self, request: Request) -> Response:
        """Get user's current subscription."""
        try:
            user = self.get_supabase_user()
            client = get_supabase_client()

            subscription = client.get_user_subscription(user.id)
            if not subscription:
                # Return default free tier subscription
                subscription = {
                    'tier': 'free',
                    'status': 'active',
                    'monthly_search_limit': 100,
                    'monthly_api_limit': 0,
                    'expires_at': None
                }

            return Response(subscription)

        except SupabaseClientError as e:
            logger.error(f"Error fetching subscription for {user.id}: {str(e)}")
            return Response(
                {'error': 'Failed to fetch subscription'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class UserUsageView(SupabaseBaseView):
    """
    Get user's usage statistics.

    GET: Retrieve current month's usage
    GET ?month=YYYY-MM: Retrieve specific month's usage
    """

    def get(self, request: Request) -> Response:
        """Get user's usage statistics."""
        try:
            user = self.get_supabase_user()
            client = get_supabase_client()

            # Parse month parameter if provided
            month_param = request.query_params.get('month')
            if month_param:
                try:
                    year, month = map(int, month_param.split('-'))
                    target_month = date(year, month, 1)
                except ValueError:
                    return Response(
                        {'error': 'Invalid month format. Use YYYY-MM'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            else:
                target_month = date.today().replace(day=1)

            # Get usage data
            usage = client.get_monthly_usage(user.id, target_month)

            # Get subscription for limits
            subscription = client.get_user_subscription(user.id)
            if subscription:
                usage['limits'] = {
                    'search_limit': subscription.get('monthly_search_limit', 100),
                    'api_limit': subscription.get('monthly_api_limit', 0)
                }
            else:
                usage['limits'] = {
                    'search_limit': 100,
                    'api_limit': 0
                }

            # Calculate percentages
            search_limit = usage['limits']['search_limit']
            api_limit = usage['limits']['api_limit']

            usage['percentages'] = {
                'search': min(100, (usage['search_count'] / search_limit * 100)) if search_limit > 0 else 0,
                'api': min(100, (usage['api_call_count'] / api_limit * 100)) if api_limit > 0 else 0
            }

            return Response(usage)

        except SupabaseClientError as e:
            logger.error(f"Error fetching usage for {user.id}: {str(e)}")
            return Response(
                {'error': 'Failed to fetch usage statistics'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class CommunicationPreferencesView(SupabaseBaseView):
    """
    Manage user communication preferences.

    GET: Retrieve preferences
    PUT/PATCH: Update preferences
    """

    def get(self, request: Request) -> Response:
        """Get user's communication preferences."""
        try:
            user = self.get_supabase_user()
            client = get_supabase_client()

            preferences = client.get_communication_preferences(user.id)
            if not preferences:
                # Return default preferences
                preferences = {
                    'email_notifications': True,
                    'security_alerts': True,
                    'product_updates': False,
                    'marketing_emails': False,
                    'usage_reports': True,
                    'browser_notifications': False,
                    'api_limit_warnings': True,
                    'preferred_contact_method': 'email'
                }

            return Response(preferences)

        except SupabaseClientError as e:
            logger.error(f"Error fetching communication preferences for {user.id}: {str(e)}")
            return Response(
                {'error': 'Failed to fetch communication preferences'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def put(self, request: Request) -> Response:
        """Update communication preferences (full update)."""
        return self._update_preferences(request)

    def patch(self, request: Request) -> Response:
        """Update communication preferences (partial update)."""
        return self._update_preferences(request)

    def _update_preferences(self, request: Request) -> Response:
        """Handle preference updates."""
        try:
            user = self.get_supabase_user()
            client = get_supabase_client()

            # Define allowed fields
            allowed_fields = {
                'email_notifications', 'security_alerts', 'product_updates',
                'marketing_emails', 'usage_reports', 'browser_notifications',
                'api_limit_warnings', 'preferred_contact_method'
            }

            # Filter update data
            update_data = {
                k: v for k, v in request.data.items()
                if k in allowed_fields
            }

            if not update_data:
                return Response(
                    {'error': 'No valid fields to update'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Update preferences
            updated_preferences = client.update_communication_preferences(user.id, update_data)

            # Log the update
            client.log_audit_event({
                'user_id': user.id,
                'action': 'preferences_update',
                'resource': 'communication_preferences',
                'ip_address': self.get_client_ip(request),
                'details': {'updated_fields': list(update_data.keys())},
                'success': True
            })

            return Response(updated_preferences)

        except SupabaseClientError as e:
            logger.error(f"Error updating preferences for {user.id}: {str(e)}")
            return Response(
                {'error': 'Failed to update preferences'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def get_client_ip(self, request: Request) -> str:
        """Extract client IP from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip or '127.0.0.1'


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def increment_usage(request: Request) -> Response:
    """
    Increment usage counter for authenticated user.

    POST data:
    {
        "type": "search|api|download",
        "amount": 1
    }
    """
    if not isinstance(request.user, SupabaseUser):
        return Response(
            {'error': 'Supabase authentication required'},
            status=status.HTTP_401_UNAUTHORIZED
        )

    try:
        usage_type = request.data.get('type')
        amount = request.data.get('amount', 1)

        if not usage_type or usage_type not in ['search', 'api', 'download']:
            return Response(
                {'error': 'Invalid usage type. Must be: search, api, or download'},
                status=status.HTTP_400_BAD_REQUEST
            )

        client = get_supabase_client()
        updated_usage = client.increment_usage(request.user.id, usage_type, amount)

        return Response(updated_usage)

    except SupabaseClientError as e:
        logger.error(f"Error incrementing usage for {request.user.id}: {str(e)}")
        return Response(
            {'error': 'Failed to update usage'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def check_limits(request: Request) -> Response:
    """
    Check if user has exceeded their usage limits.
    """
    if not isinstance(request.user, SupabaseUser):
        return Response(
            {'error': 'Supabase authentication required'},
            status=status.HTTP_401_UNAUTHORIZED
        )

    try:
        client = get_supabase_client()
        limit_check = client.check_user_limits(request.user.id)

        return Response(limit_check)

    except SupabaseClientError as e:
        logger.error(f"Error checking limits for {request.user.id}: {str(e)}")
        return Response(
            {'error': 'Failed to check usage limits'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@method_decorator(csrf_exempt, name='dispatch')
class SupabaseWebhookView(APIView):
    """
    Handle webhooks from Supabase for user events.

    This endpoint receives notifications about user signup, deletion, etc.
    """
    authentication_classes = []
    permission_classes = []

    def post(self, request: Request) -> JsonResponse:
        """Handle Supabase webhook events."""
        try:
            # Verify webhook signature if configured
            webhook_secret = getattr(settings, 'SUPABASE_WEBHOOK_SECRET', None)
            if webhook_secret:
                signature = request.META.get('HTTP_X_WEBHOOK_SIGNATURE')
                if not self.verify_signature(request.body, signature, webhook_secret):
                    return JsonResponse({'error': 'Invalid signature'}, status=403)

            event_type = request.data.get('type')
            event_data = request.data.get('record', {})

            logger.info(f"Received Supabase webhook: {event_type}")

            if event_type == 'INSERT' and 'auth.users' in str(event_data):
                # Handle new user signup
                self.handle_user_signup(event_data)
            elif event_type == 'DELETE':
                # Handle user deletion
                self.handle_user_deletion(event_data)

            return JsonResponse({'status': 'success'})

        except Exception as e:
            logger.error(f"Webhook error: {str(e)}")
            return JsonResponse({'error': 'Webhook processing failed'}, status=500)

    def verify_signature(self, payload: bytes, signature: str, secret: str) -> bool:
        """Verify webhook signature."""
        # TODO: Implement signature verification
        # This would typically involve HMAC verification
        return True

    def handle_user_signup(self, user_data: Dict[str, Any]) -> None:
        """Handle new user signup webhook."""
        # Additional processing after user creation
        # The database trigger should have already created the profile
        logger.info(f"New user signed up: {user_data.get('email')}")

    def handle_user_deletion(self, user_data: Dict[str, Any]) -> None:
        """Handle user deletion webhook."""
        logger.info(f"User deleted: {user_data.get('id')}")
        # Perform any cleanup operations if needed