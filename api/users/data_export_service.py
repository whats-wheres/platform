import json
import csv
import xml.etree.ElementTree as ET
from io import StringIO
from datetime import timedelta
from django.core.serializers import serialize
from django.utils import timezone
from django.conf import settings
from .models import (
    UserProfile, APIUsage, MonthlyUsage, AuditLog, 
    UserConsent, UserSession, PasswordHistory, 
    CommunicationPreferences, MFAConfiguration, TrustedDevice
)


class DataExportService:
    """Service for exporting user data in various formats"""
    
    def __init__(self, user, export_format='json', db_alias=None):
        self.user = user
        self.export_format = export_format.lower()
        self.db_alias = db_alias
    
    def export_user_data(self, include_billing=True, include_usage_data=True, include_audit_logs=False):
        """Export all user data"""
        data = {
            'export_info': {
                'user_id': self.user.id,
                'username': self.user.username,
                'exported_at': timezone.now().isoformat(),
                'format': self.export_format
            },
            'user_account': self._get_user_account_data(),
            'profile': self._get_profile_data(),
        }
        
        # Optional data sections
        if include_usage_data:
            data['usage_data'] = self._get_usage_data()
        
        if include_billing:
            data['billing_data'] = self._get_billing_data()
        
        if include_audit_logs:
            data['audit_logs'] = self._get_audit_logs()
        
        # Additional data sections
        data['consents'] = self._get_consent_data()
        data['communication_preferences'] = self._get_communication_preferences()
        data['sessions'] = self._get_session_data()
        data['mfa_configuration'] = self._get_mfa_data()
        data['trusted_devices'] = self._get_trusted_devices()
        
        return self._format_data(data)
    
    def _get_user_account_data(self):
        """Get basic user account information"""
        return {
            'username': self.user.username,
            'email': self.user.email,
            'first_name': self.user.first_name,
            'last_name': self.user.last_name,
            'is_active': self.user.is_active,
            'date_joined': self.user.date_joined.isoformat(),
            'last_login': self.user.last_login.isoformat() if self.user.last_login else None,
        }
    
    def _get_profile_data(self):
        """Get user profile information"""
        try:
            if self.db_alias:
                profile = UserProfile.objects.using(self.db_alias).get(user=self.user)
            else:
                profile = self.user.profile
            return {
                'subscription_tier': profile.subscription_tier,
                'subscription_expires': profile.subscription_expires.isoformat() if profile.subscription_expires else None,
                'theme_preference': profile.theme_preference,
                'organization': profile.organization,
                'job_title': profile.job_title,
                'industry': profile.industry,
                'company_size': profile.company_size,
                'language': profile.language,
                'country': profile.country,
                'currency': profile.currency,
                'date_format': profile.date_format,
                'referral_source': profile.referral_source,
                'account_verified': profile.account_verified,
                'verification_method': profile.verification_method,
                'default_search_radius': profile.default_search_radius,
                'preferred_data_formats': profile.preferred_data_formats,
                'saved_searches': profile.saved_searches,
                'workspace_settings': profile.workspace_settings,
                'analytics_enabled': profile.analytics_enabled,
                'performance_tracking': profile.performance_tracking,
                'email_verified': profile.email_verified,
                'created_at': profile.created_at.isoformat(),
                'updated_at': profile.updated_at.isoformat(),
            }
        except UserProfile.DoesNotExist:
            return {}
    
    def _get_usage_data(self):
        """Get user usage statistics"""
        # Get monthly usage data
        monthly_usage = []
        queryset = MonthlyUsage.objects.filter(user=self.user).order_by('-month')
        if self.db_alias:
            queryset = queryset.using(self.db_alias)
        for usage in queryset:
            monthly_usage.append({
                'month': usage.month.isoformat(),
                'search_count': usage.search_count,
                'api_call_count': usage.api_call_count,
                'export_count': usage.export_count,
                'overage_charges': float(usage.overage_charges),
                'last_updated': usage.last_updated.isoformat(),
            })
        
        # Get recent API usage (last 30 days for privacy)
        recent_cutoff = timezone.now() - timedelta(days=30)
        api_usage = []
        queryset = APIUsage.objects.filter(user=self.user, timestamp__gte=recent_cutoff).order_by('-timestamp')[:100]
        if self.db_alias:
            queryset = queryset.using(self.db_alias)
        for usage in queryset:
            api_usage.append({
                'endpoint': usage.endpoint,
                'method': usage.request_method,
                'status': usage.response_status,
                'timestamp': usage.timestamp.isoformat(),
                'response_time_ms': usage.response_time_ms,
            })
        
        return {
            'monthly_usage': monthly_usage,
            'recent_api_usage': api_usage,
        }
    
    def _get_billing_data(self):
        """Get billing-related data (if available)"""
        # Billing functionality has been removed
        return {'message': 'Billing functionality not available'}
    
    def _get_audit_logs(self):
        """Get audit logs (last 90 days for privacy)"""
        recent_cutoff = timezone.now() - timedelta(days=90)
        logs = []
        queryset = AuditLog.objects.filter(user=self.user, timestamp__gte=recent_cutoff).order_by('-timestamp')[:500]
        if self.db_alias:
            queryset = queryset.using(self.db_alias)
        for log in queryset:
            logs.append({
                'action': log.action,
                'resource': log.resource,
                'timestamp': log.timestamp.isoformat(),
                'success': log.success,
                'details': log.details,
            })
        return logs
    
    def _get_consent_data(self):
        """Get user consent records"""
        consents = []
        queryset = UserConsent.objects.filter(user=self.user)
        if self.db_alias:
            queryset = queryset.using(self.db_alias)
        for consent in queryset:
            consents.append({
                'consent_type': consent.consent_type,
                'granted': consent.granted,
                'granted_date': consent.granted_date.isoformat() if consent.granted_date else None,
                'withdrawn_date': consent.withdrawn_date.isoformat() if consent.withdrawn_date else None,
                'version': consent.version,
                'created_at': consent.created_at.isoformat(),
            })
        return consents
    
    def _get_communication_preferences(self):
        """Get communication preferences"""
        try:
            if self.db_alias:
                prefs = CommunicationPreferences.objects.using(self.db_alias).get(user=self.user)
            else:
                prefs = self.user.communication_preferences
            return {
                'email_enabled': prefs.email_enabled,
                'sms_enabled': prefs.sms_enabled,
                'push_enabled': prefs.push_enabled,
                'security_alerts': prefs.security_alerts,
                'product_updates': prefs.product_updates,
                'marketing': prefs.marketing,
                'newsletter': prefs.newsletter,
                'usage_reports': prefs.usage_reports,
                'billing_notifications': prefs.billing_notifications,
                'digest_frequency': prefs.digest_frequency,
                'quiet_hours_start': prefs.quiet_hours_start.isoformat() if prefs.quiet_hours_start else None,
                'quiet_hours_end': prefs.quiet_hours_end.isoformat() if prefs.quiet_hours_end else None,
                'timezone': prefs.timezone,
                'phone_verified': prefs.phone_verified,
            }
        except CommunicationPreferences.DoesNotExist:
            return {}
    
    def _get_session_data(self):
        """Get active session data"""
        sessions = []
        queryset = UserSession.objects.filter(user=self.user, is_active=True)
        if self.db_alias:
            queryset = queryset.using(self.db_alias)
        for session in queryset:
            sessions.append({
                'ip_address': str(session.ip_address),
                'location_country': session.location_country,
                'location_city': session.location_city,
                'created_at': session.created_at.isoformat(),
                'last_activity': session.last_activity.isoformat(),
            })
        return sessions
    
    def _get_mfa_data(self):
        """Get MFA configuration (without secrets)"""
        try:
            if self.db_alias:
                mfa = MFAConfiguration.objects.using(self.db_alias).get(user=self.user)
            else:
                mfa = self.user.mfa_config
            return {
                'mfa_enabled': mfa.mfa_enabled,
                'primary_method': mfa.primary_method,
                'backup_method': mfa.backup_method,
                'totp_verified': mfa.totp_verified,
                'available_backup_codes': mfa.available_backup_codes,
                'recovery_email': mfa.recovery_email,
                'require_mfa_for_admin': mfa.require_mfa_for_admin,
                'require_mfa_for_api': mfa.require_mfa_for_api,
                'remember_device_days': mfa.remember_device_days,
                'enabled_at': mfa.enabled_at.isoformat() if mfa.enabled_at else None,
                'last_used': mfa.last_used.isoformat() if mfa.last_used else None,
            }
        except MFAConfiguration.DoesNotExist:
            return {}
    
    def _get_trusted_devices(self):
        """Get trusted device information"""
        devices = []
        queryset = TrustedDevice.objects.filter(user=self.user, is_active=True)
        if self.db_alias:
            queryset = queryset.using(self.db_alias)
        for device in queryset:
            devices.append({
                'device_name': device.device_name,
                'device_type': device.device_type,
                'trusted_until': device.trusted_until.isoformat() if device.trusted_until else None,
                'created_at': device.created_at.isoformat(),
                'last_used': device.last_used.isoformat(),
                'usage_count': device.usage_count,
            })
        return devices
    
    def _format_data(self, data):
        """Format data according to requested format"""
        if self.export_format == 'json':
            return json.dumps(data, indent=2, ensure_ascii=False)
        elif self.export_format == 'csv':
            return self._convert_to_csv(data)
        elif self.export_format == 'xml':
            return self._convert_to_xml(data)
        else:
            raise ValueError(f"Unsupported format: {self.export_format}")
    
    def _convert_to_csv(self, data):
        """Convert data to CSV format"""
        output = StringIO()
        
        # Write user account data
        writer = csv.writer(output)
        writer.writerow(['User Account Data'])
        writer.writerow(['Field', 'Value'])
        
        for key, value in data.get('user_account', {}).items():
            writer.writerow([key, str(value)])
        
        writer.writerow([])  # Empty row
        
        # Write profile data
        writer.writerow(['Profile Data'])
        writer.writerow(['Field', 'Value'])
        for key, value in data.get('profile', {}).items():
            writer.writerow([key, str(value)])
        
        # Add other sections as needed
        # For complex nested data, we'd need more sophisticated CSV handling
        
        return output.getvalue()
    
    def _convert_to_xml(self, data):
        """Convert data to XML format"""
        root = ET.Element('user_data_export')
        
        def dict_to_xml(dictionary, parent):
            for key, value in dictionary.items():
                element = ET.SubElement(parent, key)
                if isinstance(value, dict):
                    dict_to_xml(value, element)
                elif isinstance(value, list):
                    for item in value:
                        item_elem = ET.SubElement(element, 'item')
                        if isinstance(item, dict):
                            dict_to_xml(item, item_elem)
                        else:
                            item_elem.text = str(item)
                else:
                    element.text = str(value)
        
        dict_to_xml(data, root)
        return ET.tostring(root, encoding='unicode', method='xml')