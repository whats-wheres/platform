"""
GDPR Compliance Views for Supabase Integration

This module provides Django REST Framework views for GDPR compliance features
including data export (Article 20), deletion requests (Article 17), and audit logs.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Dict, Any

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from rest_framework import status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .supabase_auth import SupabaseJWTAuthentication, SupabaseUser
from .supabase_client import get_supabase_client, SupabaseClientError

logger = logging.getLogger(__name__)


class DataExportView(APIView):
    """
    GDPR Article 20: Right to Data Portability

    Allows users to request and download all their personal data
    in a machine-readable format.
    """
    authentication_classes = [SupabaseJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request: Request) -> Response:
        """
        Create a new data export request.

        POST data:
        {
            "format": "json|csv|xml"
        }
        """
        if not isinstance(request.user, SupabaseUser):
            return Response(
                {'error': 'Supabase authentication required'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        try:
            export_format = request.data.get('format', 'json')
            if export_format not in ['json', 'csv', 'xml']:
                return Response(
                    {'error': 'Invalid format. Supported formats: json, csv, xml'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            client = get_supabase_client()

            # Check for existing pending requests
            existing_requests = client.client.table('data_export_requests').select('*').eq('user_id', request.user.id).eq('status', 'pending').execute()

            if existing_requests.data:
                return Response(
                    {'error': 'You already have a pending data export request'},
                    status=status.HTTP_409_CONFLICT
                )

            # Create export request
            export_request = {
                'user_id': request.user.id,
                'export_format': export_format,
                'status': 'pending'
            }

            response = client.client.table('data_export_requests').insert(export_request).execute()

            if response.data:
                request_data = response.data[0]

                # Log the request
                client.log_audit_event({
                    'user_id': request.user.id,
                    'action': 'data_export_request',
                    'resource': 'user_data',
                    'ip_address': self.get_client_ip(request),
                    'details': {'format': export_format},
                    'success': True
                })

                # In a real implementation, you would trigger an async job here
                # For now, we'll immediately process simple exports
                self._process_export_request(request_data['id'])

                return Response({
                    'success': True,
                    'request_id': request_data['id'],
                    'status': 'pending',
                    'message': 'Export request created. You will receive an email when ready.'
                })

            return Response(
                {'error': 'Failed to create export request'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        except SupabaseClientError as e:
            logger.error(f"Error creating export request for {request.user.id}: {str(e)}")
            return Response(
                {'error': 'Failed to create export request'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def get(self, request: Request) -> Response:
        """Get user's data export requests."""
        if not isinstance(request.user, SupabaseUser):
            return Response(
                {'error': 'Supabase authentication required'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        try:
            client = get_supabase_client()

            response = (client.client.table('data_export_requests')
                       .select('id, status, export_format, created_at, completed_at, expires_at')
                       .eq('user_id', request.user.id)
                       .order('created_at', desc=True)
                       .execute())

            return Response(response.data)

        except SupabaseClientError as e:
            logger.error(f"Error fetching export requests for {request.user.id}: {str(e)}")
            return Response(
                {'error': 'Failed to fetch export requests'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _process_export_request(self, request_id: str) -> None:
        """
        Process the export request asynchronously.
        In a real implementation, this would be a Celery task or similar.
        """
        try:
            client = get_supabase_client()

            # Get the request
            request_response = (client.client.table('data_export_requests')
                               .select('*')
                               .eq('id', request_id)
                               .execute())

            if not request_response.data:
                return

            export_request = request_response.data[0]
            user_id = export_request['user_id']

            # Update status to processing
            client.client.table('data_export_requests').update({
                'status': 'processing',
                'started_at': datetime.utcnow().isoformat()
            }).eq('id', request_id).execute()

            # Collect all user data
            user_data = self._collect_user_data(user_id)

            # Format data according to requested format
            if export_request['export_format'] == 'json':
                formatted_data = json.dumps(user_data, indent=2, default=str)
                content_type = 'application/json'
            elif export_request['export_format'] == 'csv':
                formatted_data = self._format_as_csv(user_data)
                content_type = 'text/csv'
            else:  # xml
                formatted_data = self._format_as_xml(user_data)
                content_type = 'application/xml'

            # In a real implementation, save to secure file storage
            # For now, we'll just mark as completed
            file_path = f"exports/{user_id}_{request_id}.{export_request['export_format']}"
            file_size = len(formatted_data.encode('utf-8'))

            # Update request as completed
            client.client.table('data_export_requests').update({
                'status': 'completed',
                'completed_at': datetime.utcnow().isoformat(),
                'file_path': file_path,
                'file_size_bytes': file_size
            }).eq('id', request_id).execute()

            logger.info(f"Data export completed for request {request_id}")

        except Exception as e:
            logger.error(f"Error processing export request {request_id}: {str(e)}")

            # Mark as failed
            try:
                client = get_supabase_client()
                client.client.table('data_export_requests').update({
                    'status': 'failed',
                    'error_message': str(e)
                }).eq('id', request_id).execute()
            except:
                pass

    def _collect_user_data(self, user_id: str) -> Dict[str, Any]:
        """Collect all user data for export."""
        try:
            client = get_supabase_client()

            # Collect data from all relevant tables
            user_data = {
                'export_info': {
                    'generated_at': datetime.utcnow().isoformat(),
                    'user_id': user_id,
                    'format': 'GDPR Article 20 Data Export'
                },
                'profile': None,
                'subscription': None,
                'usage_history': [],
                'api_usage': [],
                'communication_preferences': None,
                'audit_log': []
            }

            # User profile
            profile_response = client.client.table('user_profiles').select('*').eq('id', user_id).execute()
            if profile_response.data:
                user_data['profile'] = profile_response.data[0]

            # Subscription
            subscription_response = (client.client.table('subscriptions')
                                   .select('*')
                                   .eq('user_id', user_id)
                                   .execute())
            user_data['subscription'] = subscription_response.data

            # Usage history
            usage_response = (client.client.table('monthly_usage')
                            .select('*')
                            .eq('user_id', user_id)
                            .order('month', desc=True)
                            .execute())
            user_data['usage_history'] = usage_response.data

            # API usage (last 90 days)
            three_months_ago = (datetime.utcnow() - timedelta(days=90)).isoformat()
            api_usage_response = (client.client.table('api_usage')
                                .select('*')
                                .eq('user_id', user_id)
                                .gte('created_at', three_months_ago)
                                .order('created_at', desc=True)
                                .execute())
            user_data['api_usage'] = api_usage_response.data

            # Communication preferences
            prefs_response = (client.client.table('communication_preferences')
                            .select('*')
                            .eq('user_id', user_id)
                            .execute())
            if prefs_response.data:
                user_data['communication_preferences'] = prefs_response.data[0]

            # Audit log (last 12 months)
            one_year_ago = (datetime.utcnow() - timedelta(days=365)).isoformat()
            audit_response = (client.client.table('audit_log')
                            .select('*')
                            .eq('user_id', user_id)
                            .gte('created_at', one_year_ago)
                            .order('created_at', desc=True)
                            .execute())
            user_data['audit_log'] = audit_response.data

            return user_data

        except Exception as e:
            logger.error(f"Error collecting user data for {user_id}: {str(e)}")
            raise

    def _format_as_csv(self, user_data: Dict[str, Any]) -> str:
        """Format user data as CSV."""
        # Simplified CSV export - in practice, you'd want proper CSV formatting
        lines = []
        lines.append("Section,Field,Value")

        for section, data in user_data.items():
            if isinstance(data, dict):
                for key, value in data.items():
                    lines.append(f"{section},{key},{value}")
            elif isinstance(data, list):
                for i, item in enumerate(data):
                    if isinstance(item, dict):
                        for key, value in item.items():
                            lines.append(f"{section}[{i}],{key},{value}")
                    else:
                        lines.append(f"{section},{i},{item}")
            else:
                lines.append(f"{section},,{data}")

        return "\n".join(lines)

    def _format_as_xml(self, user_data: Dict[str, Any]) -> str:
        """Format user data as XML."""
        # Simplified XML export
        xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<user_data>']

        for section, data in user_data.items():
            xml_lines.append(f'  <{section}>')
            if isinstance(data, dict):
                for key, value in data.items():
                    xml_lines.append(f'    <{key}>{value}</{key}>')
            elif isinstance(data, list):
                for item in data:
                    xml_lines.append('    <item>')
                    if isinstance(item, dict):
                        for key, value in item.items():
                            xml_lines.append(f'      <{key}>{value}</{key}>')
                    else:
                        xml_lines.append(f'      {item}')
                    xml_lines.append('    </item>')
            else:
                xml_lines.append(f'    {data}')
            xml_lines.append(f'  </{section}>')

        xml_lines.append('</user_data>')
        return '\n'.join(xml_lines)

    def get_client_ip(self, request: Request) -> str:
        """Extract client IP from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip or '127.0.0.1'


class DataDeletionView(APIView):
    """
    GDPR Article 17: Right to Erasure ("Right to be Forgotten")

    Allows users to request deletion of their personal data.
    """
    authentication_classes = [SupabaseJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request: Request) -> Response:
        """
        Request account deletion.

        POST data:
        {
            "reason": "optional reason for deletion"
        }
        """
        if not isinstance(request.user, SupabaseUser):
            return Response(
                {'error': 'Supabase authentication required'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        try:
            reason = request.data.get('reason', '')
            client = get_supabase_client()

            # Check if user already has a pending deletion request
            profile = client.get_user_profile(request.user.id)
            if profile and profile.get('deletion_requested'):
                return Response(
                    {
                        'error': 'Deletion already requested',
                        'deletion_scheduled_date': profile.get('deletion_scheduled_date')
                    },
                    status=status.HTTP_409_CONFLICT
                )

            # Create deletion request
            update_data = {
                'deletion_requested': True,
                'deletion_requested_date': datetime.utcnow().isoformat(),
                'deletion_scheduled_date': (datetime.utcnow() + timedelta(days=30)).isoformat(),
                'deleted_reason': reason
            }

            client.update_user_profile(request.user.id, update_data)

            # Log the deletion request
            client.log_audit_event({
                'user_id': request.user.id,
                'action': 'data_deletion_request',
                'resource': 'account_deletion',
                'ip_address': self.get_client_ip(request),
                'details': {'reason': reason},
                'success': True
            })

            return Response({
                'success': True,
                'message': 'Deletion request submitted. Your account will be deleted in 30 days.',
                'deletion_scheduled_date': update_data['deletion_scheduled_date'],
                'cancellation_deadline': update_data['deletion_scheduled_date']
            })

        except SupabaseClientError as e:
            logger.error(f"Error requesting deletion for {request.user.id}: {str(e)}")
            return Response(
                {'error': 'Failed to process deletion request'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def delete(self, request: Request) -> Response:
        """Cancel pending deletion request."""
        if not isinstance(request.user, SupabaseUser):
            return Response(
                {'error': 'Supabase authentication required'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        try:
            client = get_supabase_client()

            # Cancel deletion request
            update_data = {
                'deletion_requested': False,
                'deletion_requested_date': None,
                'deletion_scheduled_date': None,
                'deleted_reason': ''
            }

            client.update_user_profile(request.user.id, update_data)

            # Log the cancellation
            client.log_audit_event({
                'user_id': request.user.id,
                'action': 'data_deletion_cancelled',
                'resource': 'account_deletion',
                'ip_address': self.get_client_ip(request),
                'details': {},
                'success': True
            })

            return Response({
                'success': True,
                'message': 'Deletion request cancelled successfully.'
            })

        except SupabaseClientError as e:
            logger.error(f"Error cancelling deletion for {request.user.id}: {str(e)}")
            return Response(
                {'error': 'Failed to cancel deletion request'},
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


class AuditLogView(APIView):
    """
    View user's audit log for transparency.

    Allows users to see what actions have been performed on their account.
    """
    authentication_classes = [SupabaseJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request: Request) -> Response:
        """Get user's audit log entries."""
        if not isinstance(request.user, SupabaseUser):
            return Response(
                {'error': 'Supabase authentication required'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        try:
            client = get_supabase_client()

            # Parse query parameters
            limit = min(int(request.query_params.get('limit', 50)), 100)
            offset = int(request.query_params.get('offset', 0))
            action_filter = request.query_params.get('action')

            # Build query
            query = (client.client.table('audit_log')
                    .select('action, resource, details, ip_address, success, created_at')
                    .eq('user_id', request.user.id)
                    .order('created_at', desc=True)
                    .range(offset, offset + limit - 1))

            if action_filter:
                query = query.eq('action', action_filter)

            response = query.execute()

            return Response({
                'audit_entries': response.data,
                'total_count': len(response.data),
                'limit': limit,
                'offset': offset
            })

        except SupabaseClientError as e:
            logger.error(f"Error fetching audit log for {request.user.id}: {str(e)}")
            return Response(
                {'error': 'Failed to fetch audit log'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def gdpr_summary(request: Request) -> Response:
    """
    Get GDPR compliance summary for the user.

    Returns information about data processing, retention, and user rights.
    """
    if not isinstance(request.user, SupabaseUser):
        return Response(
            {'error': 'Supabase authentication required'},
            status=status.HTTP_401_UNAUTHORIZED
        )

    try:
        client = get_supabase_client()
        profile = client.get_user_profile(request.user.id)

        # Get basic statistics
        usage_response = client.client.table('monthly_usage').select('*').eq('user_id', request.user.id).execute()
        api_usage_response = client.client.table('api_usage').select('*').eq('user_id', request.user.id).limit(1).execute()

        return Response({
            'data_processing': {
                'purpose': 'Providing geospatial data search and API services',
                'legal_basis': 'Contract performance and legitimate interest',
                'retention_period': '7 years after account closure',
                'data_controller': 'WhatsWhere Limited'
            },
            'user_rights': {
                'access': 'Available via profile page',
                'rectification': 'Available via profile settings',
                'erasure': 'Available via deletion request',
                'portability': 'Available via data export',
                'object': 'Contact support',
                'restrict_processing': 'Contact support'
            },
            'data_categories': {
                'profile_data': bool(profile),
                'usage_data': len(usage_response.data) > 0,
                'api_logs': len(api_usage_response.data) > 0,
                'communication_preferences': True
            },
            'current_status': {
                'account_active': not profile.get('is_deleted', False) if profile else True,
                'deletion_requested': profile.get('deletion_requested', False) if profile else False,
                'deletion_scheduled_date': profile.get('deletion_scheduled_date') if profile else None
            }
        })

    except SupabaseClientError as e:
        logger.error(f"Error fetching GDPR summary for {request.user.id}: {str(e)}")
        return Response(
            {'error': 'Failed to fetch GDPR summary'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )