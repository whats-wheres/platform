from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.utils.html import format_html
from django.urls import reverse
from django.utils import timezone
<<<<<<< HEAD
from .models import UserProfile, APIUsage, MonthlyUsage
=======
from .models import (
    UserProfile, APIUsage, MonthlyUsage, AuditLog, 
    UserConsent, DataExportRequest, UserSession, 
    PasswordHistory, PasswordPolicy, CommunicationPreferences,
    MFAConfiguration, TrustedDevice
)
>>>>>>> origin/main

class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    readonly_fields = ('api_key', 'created_at', 'updated_at', 'verification_token', 'verification_expires')
    fieldsets = (
        ('Subscription', {
            'fields': ('subscription_tier', 'subscription_expires')
        }),
        ('Usage Limits', {
            'fields': ('monthly_search_limit', 'monthly_api_limit')
        }),
        ('API Access', {
            'fields': ('api_key',),
            'classes': ('collapse',)
        }),
        ('Email Verification', {
            'fields': ('email_verified', 'verification_token', 'verification_expires'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

class CustomUserAdmin(UserAdmin):
    inlines = (UserProfileInline,)
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'get_subscription_tier', 'get_email_verified', 'date_joined')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'profile__subscription_tier', 'profile__email_verified')
    search_fields = ('username', 'first_name', 'last_name', 'email')
    ordering = ('-date_joined',)
    
    def get_subscription_tier(self, obj):
        return obj.profile.get_subscription_tier_display() if hasattr(obj, 'profile') else 'No Profile'
    get_subscription_tier.short_description = 'Subscription'
    get_subscription_tier.admin_order_field = 'profile__subscription_tier'
    
    def get_email_verified(self, obj):
        if hasattr(obj, 'profile'):
            return '✅' if obj.profile.email_verified else '❌'
        return '?'
    get_email_verified.short_description = 'Email Verified'
    get_email_verified.admin_order_field = 'profile__email_verified'

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'subscription_tier', 'email_verified', 'subscription_active', 'created_at')
    list_filter = ('subscription_tier', 'email_verified', 'created_at')
    search_fields = ('user__username', 'user__email', 'user__first_name', 'user__last_name')
    readonly_fields = ('api_key', 'created_at', 'updated_at', 'subscription_active', 'is_pro_user', 'has_api_access')
    
    fieldsets = (
        ('User', {
            'fields': ('user',)
        }),
        ('Subscription', {
            'fields': ('subscription_tier', 'subscription_expires', 'subscription_active')
        }),
        ('Usage Limits', {
            'fields': ('monthly_search_limit', 'monthly_api_limit')
        }),
        ('API Access', {
            'fields': ('api_key', 'has_api_access'),
            'classes': ('collapse',)
        }),
        ('Email Verification', {
            'fields': ('email_verified', 'verification_token', 'verification_expires'),
            'classes': ('collapse',)
        }),
        ('Properties', {
            'fields': ('is_pro_user',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    actions = ['verify_email', 'generate_new_api_key', 'upgrade_to_pro', 'downgrade_to_free']
    
    def verify_email(self, request, queryset):
        updated = queryset.update(email_verified=True, verification_token=None, verification_expires=None)
        self.message_user(request, f'{updated} user(s) email verified.')
    verify_email.short_description = 'Verify email for selected users'
    
    def generate_new_api_key(self, request, queryset):
        for profile in queryset:
            profile.api_key = profile.generate_api_key()
            profile.save(update_fields=['api_key'])
        self.message_user(request, f'{queryset.count()} API key(s) regenerated.')
    generate_new_api_key.short_description = 'Generate new API keys'
    
    def upgrade_to_pro(self, request, queryset):
        updated = queryset.update(subscription_tier='pro')
        self.message_user(request, f'{updated} user(s) upgraded to Pro.')
    upgrade_to_pro.short_description = 'Upgrade to Pro tier'
    
    def downgrade_to_free(self, request, queryset):
        updated = queryset.update(subscription_tier='free', subscription_expires=None)
        self.message_user(request, f'{updated} user(s) downgraded to Free tier.')
    downgrade_to_free.short_description = 'Downgrade to Free tier'

@admin.register(APIUsage)
class APIUsageAdmin(admin.ModelAdmin):
    list_display = ('user', 'endpoint', 'request_method', 'response_status', 'timestamp', 'response_time_ms', 'ip_address')
    list_filter = ('request_method', 'response_status', 'timestamp', 'endpoint')
    search_fields = ('user__username', 'endpoint', 'ip_address')
    readonly_fields = ('user', 'endpoint', 'request_method', 'timestamp', 'response_status', 'query_parameters', 'ip_address', 'response_time_ms')
    date_hierarchy = 'timestamp'
    ordering = ('-timestamp',)
    
    def has_add_permission(self, request):
        return False  # Don't allow manual creation
    
    def has_change_permission(self, request, obj=None):
        return False  # Read-only
    
    actions = ['export_to_csv']
    
    def export_to_csv(self, request, queryset):
        import csv
        from django.http import HttpResponse
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="api_usage.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['User', 'Endpoint', 'Method', 'Status', 'Timestamp', 'IP', 'Response Time (ms)'])
        
        for usage in queryset:
            writer.writerow([
                usage.user.username,
                usage.endpoint,
                usage.request_method,
                usage.response_status,
                usage.timestamp,
                usage.ip_address,
                usage.response_time_ms
            ])
        
        return response
    export_to_csv.short_description = 'Export selected to CSV'

@admin.register(MonthlyUsage)
class MonthlyUsageAdmin(admin.ModelAdmin):
    list_display = ('user', 'month', 'search_count', 'api_call_count', 'export_count', 'overage_charges', 'last_updated')
    list_filter = ('month', 'last_updated')
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('last_updated',)
    date_hierarchy = 'month'
    ordering = ('-month', 'user')
    
    fieldsets = (
        ('User & Period', {
            'fields': ('user', 'month')
        }),
        ('Usage Counters', {
            'fields': ('search_count', 'api_call_count', 'export_count')
        }),
        ('Billing', {
            'fields': ('overage_charges',)
        }),
        ('Metadata', {
            'fields': ('last_updated',)
        })
    )
    
    actions = ['reset_counters', 'export_billing_report']
    
    def reset_counters(self, request, queryset):
        for usage in queryset:
            usage.reset_monthly()
        self.message_user(request, f'{queryset.count()} usage record(s) reset.')
    reset_counters.short_description = 'Reset usage counters'
    
    def export_billing_report(self, request, queryset):
        import csv
        from django.http import HttpResponse
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="billing_report.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['User', 'Email', 'Month', 'Searches', 'API Calls', 'Exports', 'Overage Charges'])
        
        for usage in queryset:
            writer.writerow([
                usage.user.username,
                usage.user.email,
                usage.month.strftime('%Y-%m'),
                usage.search_count,
                usage.api_call_count,
                usage.export_count,
                usage.overage_charges
            ])
        
        return response
    export_billing_report.short_description = 'Export billing report'

# Unregister the default User admin and register our custom one
admin.site.unregister(User)
<<<<<<< HEAD
admin.site.register(User, CustomUserAdmin)
=======
admin.site.register(User, CustomUserAdmin)

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'action', 'resource', 'success', 'timestamp', 'ip_address', 'risk_score')
    list_filter = ('action', 'success', 'timestamp', 'risk_score')
    search_fields = ('user__username', 'action', 'resource', 'ip_address')
    readonly_fields = ('user', 'action', 'resource', 'timestamp', 'ip_address', 'user_agent', 'details', 'success', 'session_id', 'risk_score')
    date_hierarchy = 'timestamp'
    ordering = ('-timestamp',)
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False

@admin.register(UserConsent)
class UserConsentAdmin(admin.ModelAdmin):
    list_display = ('user', 'consent_type', 'granted', 'granted_date', 'version')
    list_filter = ('consent_type', 'granted', 'granted_date', 'version')
    search_fields = ('user__username', 'consent_type')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Consent', {
            'fields': ('user', 'consent_type', 'granted', 'version')
        }),
        ('Tracking', {
            'fields': ('granted_date', 'withdrawn_date', 'ip_address', 'user_agent')
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

@admin.register(DataExportRequest)
class DataExportRequestAdmin(admin.ModelAdmin):
    list_display = ('user', 'request_id', 'export_format', 'status', 'requested_at', 'file_size_mb')
    list_filter = ('status', 'export_format', 'requested_at')
    search_fields = ('user__username', 'request_id')
    readonly_fields = ('request_id', 'requested_at', 'completed_at', 'file_size', 'expires_at')
    
    def file_size_mb(self, obj):
        if obj.file_size:
            return f"{obj.file_size / (1024*1024):.2f} MB"
        return "-"
    file_size_mb.short_description = "File Size"

@admin.register(UserSession)
class UserSessionAdmin(admin.ModelAdmin):
    list_display = ('user', 'ip_address', 'location_country', 'is_active', 'is_suspicious', 'risk_score', 'created_at', 'last_activity')
    list_filter = ('is_active', 'is_suspicious', 'risk_score', 'location_country', 'created_at')
    search_fields = ('user__username', 'ip_address', 'device_fingerprint', 'session_key')
    readonly_fields = ('session_key', 'device_fingerprint', 'created_at', 'last_activity')
    
    actions = ['terminate_sessions', 'flag_as_suspicious']
    
    def terminate_sessions(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f'{updated} session(s) terminated.')
    terminate_sessions.short_description = 'Terminate selected sessions'
    
    def flag_as_suspicious(self, request, queryset):
        for session in queryset:
            session.flag_suspicious('Flagged by admin')
        self.message_user(request, f'{queryset.count()} session(s) flagged as suspicious.')
    flag_as_suspicious.short_description = 'Flag as suspicious'

@admin.register(PasswordPolicy)
class PasswordPolicyAdmin(admin.ModelAdmin):
    list_display = ('user', 'must_change', 'is_expired', 'complexity_score', 'is_breached', 'last_changed')
    list_filter = ('must_change', 'is_breached', 'last_changed')
    search_fields = ('user__username',)
    readonly_fields = ('last_changed', 'change_count', 'created_at', 'updated_at')
    
    actions = ['force_password_change']
    
    def force_password_change(self, request, queryset):
        updated = queryset.update(must_change=True)
        self.message_user(request, f'{updated} user(s) will be forced to change password.')
    force_password_change.short_description = 'Force password change'

@admin.register(PasswordHistory)
class PasswordHistoryAdmin(admin.ModelAdmin):
    list_display = ('user', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('user__username',)
    readonly_fields = ('user', 'password_hash', 'created_at')
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False

@admin.register(CommunicationPreferences)
class CommunicationPreferencesAdmin(admin.ModelAdmin):
    list_display = ('user', 'email_enabled', 'marketing', 'security_alerts', 'digest_frequency')
    list_filter = ('email_enabled', 'marketing', 'security_alerts', 'digest_frequency')
    search_fields = ('user__username',)
    
    fieldsets = (
        ('User', {
            'fields': ('user',)
        }),
        ('Channels', {
            'fields': ('email_enabled', 'sms_enabled', 'push_enabled')
        }),
        ('Content Preferences', {
            'fields': ('security_alerts', 'product_updates', 'marketing', 'newsletter', 'usage_reports', 'billing_notifications')
        }),
        ('Frequency & Timing', {
            'fields': ('digest_frequency', 'quiet_hours_start', 'quiet_hours_end', 'timezone')
        }),
        ('Phone', {
            'fields': ('phone_number', 'phone_verified'),
            'classes': ('collapse',)
        })
    )

@admin.register(MFAConfiguration)
class MFAConfigurationAdmin(admin.ModelAdmin):
    list_display = ('user', 'mfa_enabled', 'primary_method', 'totp_verified', 'available_backup_codes', 'last_used')
    list_filter = ('mfa_enabled', 'primary_method', 'totp_verified', 'enabled_at')
    search_fields = ('user__username',)
    readonly_fields = ('totp_secret', 'backup_codes', 'enabled_at', 'last_used', 'created_at', 'updated_at')
    
    fieldsets = (
        ('User & Status', {
            'fields': ('user', 'mfa_enabled', 'primary_method', 'backup_method')
        }),
        ('TOTP Configuration', {
            'fields': ('totp_secret', 'totp_verified'),
            'classes': ('collapse',)
        }),
        ('Backup & Recovery', {
            'fields': ('backup_codes', 'recovery_email', 'recovery_phone'),
            'classes': ('collapse',)
        }),
        ('Security Settings', {
            'fields': ('require_mfa_for_admin', 'require_mfa_for_api', 'remember_device_days')
        }),
        ('Timestamps', {
            'fields': ('enabled_at', 'last_used', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

@admin.register(TrustedDevice)
class TrustedDeviceAdmin(admin.ModelAdmin):
    list_display = ('user', 'device_name', 'device_type', 'is_trusted', 'trusted_until', 'usage_count', 'last_used')
    list_filter = ('device_type', 'is_active', 'created_at')
    search_fields = ('user__username', 'device_name', 'device_id')
    readonly_fields = ('device_id', 'usage_count', 'created_at', 'last_used')
    
    actions = ['revoke_trust', 'extend_trust']
    
    def revoke_trust(self, request, queryset):
        for device in queryset:
            device.revoke_trust()
        self.message_user(request, f'{queryset.count()} device(s) trust revoked.')
    revoke_trust.short_description = 'Revoke trust'
    
    def extend_trust(self, request, queryset):
        for device in queryset:
            device.extend_trust()
        self.message_user(request, f'{queryset.count()} device(s) trust extended.')
    extend_trust.short_description = 'Extend trust (30 days)'
>>>>>>> origin/main
