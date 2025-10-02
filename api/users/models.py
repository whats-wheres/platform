from django.contrib.auth.models import User
from django.db import models
from django.utils.crypto import get_random_string
from django.utils import timezone
from datetime import datetime, timedelta
import uuid

class UserProfile(models.Model):
    """Extended user profile with subscription and API key management"""
    
    SUBSCRIPTION_TIERS = [
        ('free', 'Free Tier'),
<<<<<<< HEAD
=======
        ('starter', 'Starter Tier'),
>>>>>>> origin/main
        ('pro', 'Pro Tier'), 
        ('enterprise', 'Enterprise Tier'),
    ]
    
<<<<<<< HEAD
=======
    THEME_CHOICES = [
        ('light', 'Light Mode'),
        ('dark', 'Dark Mode'),
        ('stealth', 'Stealth Mode'),
    ]
    
>>>>>>> origin/main
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    
    # Subscription information
    subscription_tier = models.CharField(
        max_length=20, 
        choices=SUBSCRIPTION_TIERS, 
        default='free'
    )
    subscription_expires = models.DateTimeField(null=True, blank=True)
    
    # API access
    api_key = models.CharField(max_length=64, unique=True, editable=False)
    
    # Usage limits based on tier
    monthly_search_limit = models.IntegerField(default=100)
    monthly_api_limit = models.IntegerField(default=0)
    
    # Email verification
    email_verified = models.BooleanField(default=False)
    verification_token = models.CharField(max_length=64, null=True, blank=True)
    verification_expires = models.DateTimeField(null=True, blank=True)
    
<<<<<<< HEAD
    # Stripe integration
    stripe_customer_id = models.CharField(max_length=100, null=True, blank=True, unique=True)
    stripe_subscription_id = models.CharField(max_length=100, null=True, blank=True)
=======
    
    # Theme preference
    theme_preference = models.CharField(
        max_length=10,
        choices=THEME_CHOICES,
        default='light'
    )
    
    # Professional information
    organisation = models.CharField(max_length=255, blank=True)
    job_title = models.CharField(max_length=100, blank=True)
    industry = models.CharField(max_length=100, blank=True)
    company_size = models.CharField(max_length=50, blank=True)
    
    # Locale preferences
    language = models.CharField(max_length=10, default='en')
    country = models.CharField(max_length=2, blank=True)  # ISO country code
    currency = models.CharField(max_length=3, default='USD')
    date_format = models.CharField(max_length=20, default='YYYY-MM-DD')
    
    # Account metadata
    referral_source = models.CharField(max_length=100, blank=True)
    signup_ip = models.GenericIPAddressField(null=True, blank=True)
    signup_user_agent = models.TextField(blank=True)
    account_verified = models.BooleanField(default=False)
    verification_method = models.CharField(max_length=50, blank=True)
    
    # Usage preferences
    default_search_radius = models.IntegerField(default=10)  # kilometers
    preferred_data_formats = models.JSONField(default=list)
    saved_searches = models.JSONField(default=list)
    workspace_settings = models.JSONField(default=dict)
    
    # Analytics consent (separate from marketing)
    analytics_enabled = models.BooleanField(default=True)
    performance_tracking = models.BooleanField(default=True)
    
    # Account security and lockout
    failed_login_attempts = models.IntegerField(default=0)
    lockout_until = models.DateTimeField(null=True, blank=True)
    last_failed_login = models.DateTimeField(null=True, blank=True)
    last_failed_ip = models.GenericIPAddressField(null=True, blank=True)
    
    # Data retention and GDPR
    data_retention_until = models.DateTimeField(null=True, blank=True)
    deletion_requested = models.BooleanField(default=False)
    deletion_requested_date = models.DateTimeField(null=True, blank=True)
    deletion_scheduled_date = models.DateTimeField(null=True, blank=True)
    is_anonymized = models.BooleanField(default=False)
    anonymized_date = models.DateTimeField(null=True, blank=True)
    
    # Soft delete
    is_deleted = models.BooleanField(default=False)
    deleted_date = models.DateTimeField(null=True, blank=True)
    deleted_reason = models.CharField(max_length=255, blank=True)
>>>>>>> origin/main
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'users_userprofile'
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'
    
    def save(self, *args, **kwargs):
        if not self.api_key:
            self.api_key = self.generate_api_key()
        
        # Set usage limits based on tier
        self.set_tier_limits()
        
        super().save(*args, **kwargs)
    
    def generate_api_key(self):
        """Generate unique API key for user"""
        return f"gis_{uuid.uuid4().hex[:24]}"
    
    def set_tier_limits(self):
        """Set usage limits based on subscription tier"""
        tier_limits = {
            'free': {
                'search_limit': 100,
                'api_limit': 0,
            },
<<<<<<< HEAD
            'pro': {
                'search_limit': float('inf'),  # Unlimited
                'api_limit': 10000,
            },
            'enterprise': {
                'search_limit': float('inf'),  # Unlimited
                'api_limit': 100000,
=======
            'starter': {
                'search_limit': 500,
                'api_limit': 1000,
            },
            'pro': {
                'search_limit': float('inf'),  # Unlimited
                'api_limit': 5000,
            },
            'enterprise': {
                'search_limit': float('inf'),  # Unlimited
                'api_limit': 50000,
>>>>>>> origin/main
            }
        }
        
        limits = tier_limits.get(self.subscription_tier, tier_limits['free'])
        
        # Handle infinite limits for database storage
        self.monthly_search_limit = -1 if limits['search_limit'] == float('inf') else limits['search_limit']
        self.monthly_api_limit = limits['api_limit']
    
<<<<<<< HEAD
=======
    @property
    def is_premium(self):
        """Check if user has premium subscription (starter, pro or enterprise)"""
        return self.subscription_tier in ['starter', 'pro', 'enterprise']
    
    @property
    def can_use_stealth_mode(self):
        """Check if user can access stealth mode theme"""
        return self.is_premium
    
>>>>>>> origin/main
    def get_monthly_usage(self, year=None, month=None):
        """Get usage statistics for specified month (current month if not specified)"""
        if year is None or month is None:
            now = datetime.now()
            year, month = now.year, now.month
        
        usage, created = MonthlyUsage.objects.get_or_create(
            user=self.user,
            month=datetime(year, month, 1).date(),
            defaults={'search_count': 0, 'api_call_count': 0}
        )
        return usage
    
    def has_exceeded_limits(self):
        """Check if user has exceeded monthly usage limits"""
        now = datetime.now()
        usage = self.get_monthly_usage(now.year, now.month)
        
        # Check search limit (-1 means unlimited)
        if self.monthly_search_limit > 0 and usage.search_count >= self.monthly_search_limit:
            return True
            
        # Check API limit
        if self.monthly_api_limit > 0 and usage.api_call_count >= self.monthly_api_limit:
            return True
            
        return False
    
    def get_usage_percentage(self, usage_type='search'):
        """Get usage as percentage of limit"""
        now = datetime.now()
        usage = self.get_monthly_usage(now.year, now.month)
        
        if usage_type == 'search':
            if self.monthly_search_limit <= 0:  # Unlimited
                return 0
            return min(100, (usage.search_count / self.monthly_search_limit) * 100)
        
        elif usage_type == 'api':
            if self.monthly_api_limit <= 0:  # No API access or unlimited
                return 0
            return min(100, (usage.api_call_count / self.monthly_api_limit) * 100)
        
        return 0
    
<<<<<<< HEAD
=======
    def is_account_locked(self):
        """Check if account is currently locked"""
        if self.lockout_until:
            return timezone.now() < self.lockout_until
        return False
    
    def record_failed_login(self, ip_address):
        """Record a failed login attempt and apply lockout if necessary"""
        self.failed_login_attempts += 1
        self.last_failed_login = timezone.now()
        self.last_failed_ip = ip_address
        
        # Progressive lockout: 5 attempts = 15 min, 10 = 1 hour, 15+ = 24 hours
        if self.failed_login_attempts >= 15:
            lockout_duration = timedelta(hours=24)
        elif self.failed_login_attempts >= 10:
            lockout_duration = timedelta(hours=1)
        elif self.failed_login_attempts >= 5:
            lockout_duration = timedelta(minutes=15)
        else:
            lockout_duration = None
        
        if lockout_duration:
            self.lockout_until = timezone.now() + lockout_duration
        
        self.save(update_fields=[
            'failed_login_attempts', 'last_failed_login', 
            'last_failed_ip', 'lockout_until'
        ])
    
    def reset_failed_attempts(self):
        """Reset failed login attempts after successful login"""
        self.failed_login_attempts = 0
        self.lockout_until = None
        self.last_failed_login = None
        self.last_failed_ip = None
        self.save(update_fields=[
            'failed_login_attempts', 'lockout_until',
            'last_failed_login', 'last_failed_ip'
        ])
    
    def unlock_account(self):
        """Manually unlock account (admin function)"""
        self.reset_failed_attempts()
    
>>>>>>> origin/main
    @property
    def is_pro_user(self):
        """Check if user has pro-level access"""
        return self.subscription_tier in ['pro', 'enterprise']
    
    @property
    def has_api_access(self):
        """Check if user has API access"""
<<<<<<< HEAD
        return self.subscription_tier in ['pro', 'enterprise']
=======
        return self.subscription_tier in ['starter', 'pro', 'enterprise']
>>>>>>> origin/main
    
    @property
    def subscription_active(self):
        """Check if subscription is currently active"""
        if self.subscription_tier == 'free':
            return True
        
        if self.subscription_expires:
            return timezone.now() < self.subscription_expires
        
        return False
    
    def generate_verification_token(self):
        """Generate email verification token"""
        self.verification_token = get_random_string(32)
        self.verification_expires = timezone.now() + timedelta(hours=24)
        self.save(update_fields=['verification_token', 'verification_expires'])
        return self.verification_token
    
    def verify_email(self, token):
        """Verify email with provided token"""
        if (self.verification_token == token and 
            self.verification_expires and 
            timezone.now() < self.verification_expires):
            
            self.email_verified = True
            self.verification_token = None
            self.verification_expires = None
            self.user.is_active = True
            
            self.save(update_fields=['email_verified', 'verification_token', 'verification_expires'])
            self.user.save(update_fields=['is_active'])
            
            return True
        return False
    
<<<<<<< HEAD
=======
    def request_deletion(self, reason=''):
        """Request account deletion (GDPR Article 17)"""
        self.deletion_requested = True
        self.deletion_requested_date = timezone.now()
        
        # Schedule deletion for 30 days from now (cooling-off period)
        self.deletion_scheduled_date = timezone.now() + timedelta(days=30)
        
        if reason:
            self.deleted_reason = reason
            
        self.save(update_fields=[
            'deletion_requested', 'deletion_requested_date', 
            'deletion_scheduled_date', 'deleted_reason'
        ])
        
        # Log the deletion request
        AuditLog.log_event(
            action='data_deletion',
            user=self.user,
            ip_address='127.0.0.1',  # Will be overridden by caller
            resource='account_deletion_request',
            details={'reason': reason}
        )
    
    def cancel_deletion_request(self):
        """Cancel a pending deletion request"""
        self.deletion_requested = False
        self.deletion_requested_date = None
        self.deletion_scheduled_date = None
        self.deleted_reason = ''
        self.save(update_fields=[
            'deletion_requested', 'deletion_requested_date',
            'deletion_scheduled_date', 'deleted_reason'
        ])
    
    def soft_delete(self, reason=''):
        """Soft delete the account"""
        self.is_deleted = True
        self.deleted_date = timezone.now()
        self.deleted_reason = reason
        self.user.is_active = False
        
        self.save(update_fields=['is_deleted', 'deleted_date', 'deleted_reason'])
        self.user.save(update_fields=['is_active'])
        
        # Terminate all active sessions
        UserSession.objects.filter(user=self.user, is_active=True).update(is_active=False)
    
    def anonymize_data(self):
        """Anonymize PII data while keeping statistical data"""
        self.is_anonymized = True
        self.anonymized_date = timezone.now()
        
        # Anonymize user data
        self.user.username = f"anon_{uuid.uuid4().hex[:8]}"
        self.user.email = f"deleted_{uuid.uuid4().hex[:8]}@anonymized.com"
        self.user.first_name = "Deleted"
        self.user.last_name = "User"
        
        # Clear sensitive profile data
        self.verification_token = None
        self.last_failed_ip = None
        
        self.save()
        self.user.save()
    
    @property
    def pending_deletion(self):
        """Check if account has pending deletion"""
        return (self.deletion_requested and 
                self.deletion_scheduled_date and 
                timezone.now() < self.deletion_scheduled_date)
    
    @property
    def ready_for_deletion(self):
        """Check if account is ready for permanent deletion"""
        return (self.deletion_requested and 
                self.deletion_scheduled_date and 
                timezone.now() >= self.deletion_scheduled_date)
    
>>>>>>> origin/main
    def __str__(self):
        return f"{self.user.username} - {self.subscription_tier}"

class APIUsage(models.Model):
    """Track API usage for rate limiting and analytics"""
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='api_usage')
    endpoint = models.CharField(max_length=255)
    request_method = models.CharField(max_length=10)
    timestamp = models.DateTimeField(auto_now_add=True)
    response_status = models.IntegerField()
    query_parameters = models.JSONField(default=dict)
    ip_address = models.GenericIPAddressField()
    response_time_ms = models.IntegerField(default=0)
    
    class Meta:
        db_table = 'users_apiusage'
        verbose_name = 'API Usage'
        verbose_name_plural = 'API Usage Records'
        indexes = [
            models.Index(fields=['user', 'timestamp']),
            models.Index(fields=['endpoint', 'timestamp']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.endpoint} - {self.timestamp}"

class MonthlyUsage(models.Model):
    """Track monthly usage aggregates for billing and limits"""
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='monthly_usage')
    month = models.DateField()  # First day of the month
    
    # Usage counters
    search_count = models.IntegerField(default=0)
    api_call_count = models.IntegerField(default=0)
    export_count = models.IntegerField(default=0)
    
    # Billing information
    overage_charges = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    
    # Metadata
    last_updated = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'users_monthlyusage'
        verbose_name = 'Monthly Usage'
        verbose_name_plural = 'Monthly Usage Records'
        unique_together = ['user', 'month']
        indexes = [
            models.Index(fields=['user', 'month']),
        ]
    
    def increment_search(self, count=1):
        """Thread-safe increment of search counter"""
        from django.db import transaction
        with transaction.atomic():
            self.search_count = models.F('search_count') + count
            self.save(update_fields=['search_count'])
            self.refresh_from_db()
    
    def increment_api_call(self, count=1):
        """Thread-safe increment of API call counter"""
        from django.db import transaction
        with transaction.atomic():
            self.api_call_count = models.F('api_call_count') + count
            self.save(update_fields=['api_call_count'])
            self.refresh_from_db()
    
    def increment_export(self, count=1):
        """Thread-safe increment of export counter"""
        from django.db import transaction
        with transaction.atomic():
            self.export_count = models.F('export_count') + count
            self.save(update_fields=['export_count'])
            self.refresh_from_db()
    
    def reset_monthly(self):
        """Reset counters for new billing cycle"""
        self.search_count = 0
        self.api_call_count = 0
        self.export_count = 0
        self.overage_charges = 0.00
        self.save()
    
    def __str__(self):
<<<<<<< HEAD
        return f"{self.user.username} - {self.month.strftime('%Y-%m')}"
=======
        return f"{self.user.username} - {self.month.strftime('%Y-%m')}"

class CommunicationPreferences(models.Model):
    """User preferences for communication channels and frequency"""
    
    FREQUENCY_CHOICES = [
        ('realtime', 'Real-time'),
        ('daily', 'Daily Digest'),
        ('weekly', 'Weekly Summary'),
        ('monthly', 'Monthly Summary'),
        ('never', 'Never'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='communication_preferences')
    
    # Channel preferences
    email_enabled = models.BooleanField(default=True)
    sms_enabled = models.BooleanField(default=False)
    push_enabled = models.BooleanField(default=False)
    
    # Content preferences
    security_alerts = models.BooleanField(default=True)
    product_updates = models.BooleanField(default=True)
    marketing = models.BooleanField(default=False)
    newsletter = models.BooleanField(default=False)
    usage_reports = models.BooleanField(default=True)
    billing_notifications = models.BooleanField(default=True)
    
    # Frequency settings
    digest_frequency = models.CharField(
        max_length=20, 
        choices=FREQUENCY_CHOICES, 
        default='weekly'
    )
    
    # Quiet hours
    quiet_hours_start = models.TimeField(null=True, blank=True)
    quiet_hours_end = models.TimeField(null=True, blank=True)
    timezone = models.CharField(max_length=50, default='UTC')
    
    # Phone number for SMS (if enabled)
    phone_number = models.CharField(max_length=20, blank=True)
    phone_verified = models.BooleanField(default=False)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'users_communication_preferences'
        verbose_name = 'Communication Preferences'
        verbose_name_plural = 'Communication Preferences'
    
    def can_send_notification(self, notification_type, current_time=None):
        """Check if notification can be sent based on preferences and quiet hours"""
        if current_time is None:
            current_time = timezone.now()
        
        # Check if notification type is enabled
        type_enabled = getattr(self, notification_type, False)
        if not type_enabled:
            return False
        
        # Check quiet hours
        if self.quiet_hours_start and self.quiet_hours_end:
            user_time = current_time.astimezone(timezone.get_fixed_timezone(0))  # Simple UTC handling
            current_time_only = user_time.time()
            
            if self.quiet_hours_start <= self.quiet_hours_end:
                # Normal range (e.g., 22:00 to 08:00 next day)
                if self.quiet_hours_start <= current_time_only <= self.quiet_hours_end:
                    return False
            else:
                # Overnight range (e.g., 22:00 to 08:00 next day)
                if current_time_only >= self.quiet_hours_start or current_time_only <= self.quiet_hours_end:
                    return False
        
        return True
    
    def __str__(self):
        return f"{self.user.username} - Communication Preferences"

class MFAConfiguration(models.Model):
    """Multi-factor authentication configuration for users"""
    
    MFA_METHOD_CHOICES = [
        ('totp', 'Authenticator App (TOTP)'),
        ('sms', 'SMS'),
        ('email', 'Email'),
        ('webauthn', 'Security Key/WebAuthn'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='mfa_config')
    
    # MFA settings
    mfa_enabled = models.BooleanField(default=False)
    primary_method = models.CharField(max_length=20, choices=MFA_METHOD_CHOICES, blank=True)
    backup_method = models.CharField(max_length=20, choices=MFA_METHOD_CHOICES, blank=True)
    
    # TOTP configuration
    totp_secret = models.CharField(max_length=255, blank=True)  # Should be encrypted
    totp_verified = models.BooleanField(default=False)
    
    # Backup codes
    backup_codes = models.JSONField(default=list)  # Should be encrypted
    backup_codes_used = models.JSONField(default=list)
    
    # Recovery settings
    recovery_email = models.EmailField(blank=True)
    recovery_phone = models.CharField(max_length=20, blank=True)
    
    # Security settings
    require_mfa_for_admin = models.BooleanField(default=True)
    require_mfa_for_api = models.BooleanField(default=False)
    remember_device_days = models.IntegerField(default=30)
    
    # Metadata
    enabled_at = models.DateTimeField(null=True, blank=True)
    last_used = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'users_mfa_configuration'
        verbose_name = 'MFA Configuration'
        verbose_name_plural = 'MFA Configurations'
    
    def enable_mfa(self, method='totp'):
        """Enable MFA for the user"""
        self.mfa_enabled = True
        self.primary_method = method
        self.enabled_at = timezone.now()
        self.save()
        
        # Generate backup codes
        self.generate_backup_codes()
        
        # Log the event
        AuditLog.log_event(
            action='security_violation',  # Using existing choice
            user=self.user,
            ip_address='127.0.0.1',
            resource='mfa_enabled',
            details={'method': method}
        )
    
    def disable_mfa(self):
        """Disable MFA for the user"""
        self.mfa_enabled = False
        self.primary_method = ''
        self.backup_method = ''
        self.totp_secret = ''
        self.totp_verified = False
        self.backup_codes = []
        self.backup_codes_used = []
        self.save()
    
    def generate_backup_codes(self, count=10):
        """Generate backup codes for MFA recovery"""
        import secrets
        import string
        
        codes = []
        for _ in range(count):
            code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(8))
            codes.append(code)
        
        self.backup_codes = codes
        self.backup_codes_used = []
        self.save()
        return codes
    
    def use_backup_code(self, code):
        """Use a backup code for authentication"""
        if code in self.backup_codes and code not in self.backup_codes_used:
            self.backup_codes_used.append(code)
            self.last_used = timezone.now()
            self.save()
            return True
        return False
    
    @property
    def available_backup_codes(self):
        """Get count of unused backup codes"""
        return len(set(self.backup_codes) - set(self.backup_codes_used))
    
    def __str__(self):
        status = "Enabled" if self.mfa_enabled else "Disabled"
        return f"{self.user.username} - MFA ({status})"

class TrustedDevice(models.Model):
    """Track trusted devices for MFA bypass"""
    
    DEVICE_TYPE_CHOICES = [
        ('desktop', 'Desktop Computer'),
        ('laptop', 'Laptop'),
        ('tablet', 'Tablet'),
        ('mobile', 'Mobile Phone'),
        ('unknown', 'Unknown Device'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='trusted_devices')
    device_id = models.CharField(max_length=255, unique=True)  # Browser fingerprint or device UUID
    device_name = models.CharField(max_length=100)  # User-friendly name
    device_type = models.CharField(max_length=20, choices=DEVICE_TYPE_CHOICES, default='unknown')
    
    # Device information
    user_agent = models.TextField()
    ip_address = models.GenericIPAddressField()
    
    # Trust settings
    trusted_until = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    
    # Usage tracking
    created_at = models.DateTimeField(auto_now_add=True)
    last_used = models.DateTimeField(auto_now=True)
    usage_count = models.IntegerField(default=0)
    
    class Meta:
        db_table = 'users_trusted_device'
        verbose_name = 'Trusted Device'
        verbose_name_plural = 'Trusted Devices'
        indexes = [
            models.Index(fields=['user', 'is_active']),
            models.Index(fields=['device_id']),
        ]
        ordering = ['-last_used']
    
    def save(self, *args, **kwargs):
        # Set default trust period (30 days)
        if not self.trusted_until:
            self.trusted_until = timezone.now() + timedelta(days=30)
        super().save(*args, **kwargs)
    
    def revoke_trust(self):
        """Revoke trust for this device"""
        self.is_active = False
        self.save()
    
    def extend_trust(self, days=30):
        """Extend trust period for this device"""
        self.trusted_until = timezone.now() + timedelta(days=days)
        self.save()
    
    @property
    def is_trusted(self):
        """Check if device is currently trusted"""
        return self.is_active and timezone.now() < self.trusted_until
    
    def record_usage(self):
        """Record device usage"""
        self.usage_count += 1
        self.last_used = timezone.now()
        self.save(update_fields=['usage_count', 'last_used'])
    
    def __str__(self):
        return f"{self.user.username} - {self.device_name}"


class UserConsent(models.Model):
    """Track user consent for various data processing purposes"""
    
    CONSENT_TYPES = [
        ('marketing', 'Marketing Communications'),
        ('analytics', 'Usage Analytics'),
        ('third_party', 'Third Party Sharing'),
        ('profiling', 'User Profiling'),
        ('cookies_functional', 'Functional Cookies'),
        ('cookies_analytics', 'Analytics Cookies'),
        ('cookies_marketing', 'Marketing Cookies'),
        ('data_processing', 'Personal Data Processing'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='consents')
    consent_type = models.CharField(max_length=50, choices=CONSENT_TYPES)
    granted = models.BooleanField(default=False)
    granted_date = models.DateTimeField(null=True, blank=True)
    withdrawn_date = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField(blank=True)
    version = models.CharField(max_length=20, default='1.0')  # Terms/Privacy policy version
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'users_consent'
        verbose_name = 'User Consent'
        verbose_name_plural = 'User Consents'
        unique_together = ['user', 'consent_type']
        indexes = [
            models.Index(fields=['user', 'consent_type']),
            models.Index(fields=['granted', 'granted_date']),
        ]
    
    def grant_consent(self, ip_address, user_agent='', version='1.0'):
        """Grant consent for this type"""
        self.granted = True
        self.granted_date = timezone.now()
        self.withdrawn_date = None
        self.ip_address = ip_address
        self.user_agent = user_agent
        self.version = version
        self.save()
    
    def withdraw_consent(self, ip_address, user_agent=''):
        """Withdraw consent for this type"""
        self.granted = False
        self.withdrawn_date = timezone.now()
        self.ip_address = ip_address
        self.user_agent = user_agent
        self.save()
    
    def __str__(self):
        status = "Granted" if self.granted else "Withdrawn"
        return f"{self.user.username} - {self.get_consent_type_display()} ({status})"

class DataExportRequest(models.Model):
    """Handle GDPR data export requests"""
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('expired', 'Expired'),
    ]
    
    FORMAT_CHOICES = [
        ('json', 'JSON'),
        ('csv', 'CSV'),
        ('xml', 'XML'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='data_exports')
    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    requested_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Export configuration
    export_format = models.CharField(max_length=10, choices=FORMAT_CHOICES, default='json')
    include_billing = models.BooleanField(default=True)
    include_usage_data = models.BooleanField(default=True)
    include_audit_logs = models.BooleanField(default=False)
    
    # Status and file info
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    file_path = models.CharField(max_length=255, null=True, blank=True)
    file_size = models.IntegerField(null=True, blank=True)  # Size in bytes
    expires_at = models.DateTimeField(null=True, blank=True)
    
    # Request metadata
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField(blank=True)
    error_message = models.TextField(blank=True)
    
    class Meta:
        db_table = 'users_data_export_request'
        verbose_name = 'Data Export Request'
        verbose_name_plural = 'Data Export Requests'
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['status', 'requested_at']),
        ]
        ordering = ['-requested_at']
    
    def save(self, *args, **kwargs):
        # Set expiration date when request is completed
        if self.status == 'completed' and not self.expires_at:
            self.expires_at = timezone.now() + timedelta(days=30)
        super().save(*args, **kwargs)
    
    def mark_completed(self, file_path, file_size):
        """Mark request as completed"""
        self.status = 'completed'
        self.completed_at = timezone.now()
        self.file_path = file_path
        self.file_size = file_size
        self.expires_at = timezone.now() + timedelta(days=30)
        self.save()
    
    def mark_failed(self, error_message):
        """Mark request as failed"""
        self.status = 'failed'
        self.error_message = error_message
        self.save()
    
    @property
    def is_expired(self):
        """Check if export file has expired"""
        return self.expires_at and timezone.now() > self.expires_at
    
    def __str__(self):
        return f"Export request {self.request_id} - {self.user.username} ({self.status})"

class UserSession(models.Model):
    """Track user sessions for security and analytics"""
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sessions')
    session_key = models.CharField(max_length=255, unique=True)
    
    # Device information
    device_fingerprint = models.CharField(max_length=255, blank=True)
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField(blank=True)
    
    # Location data (if available)
    location_country = models.CharField(max_length=2, blank=True)
    location_city = models.CharField(max_length=100, blank=True)
    location_timezone = models.CharField(max_length=50, blank=True)
    
    # Session metadata
    created_at = models.DateTimeField(auto_now_add=True)
    last_activity = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    
    # Security flags
    is_suspicious = models.BooleanField(default=False)
    risk_score = models.IntegerField(default=0)  # 0-100
    force_logout = models.BooleanField(default=False)
    
    class Meta:
        db_table = 'users_session'
        verbose_name = 'User Session'
        verbose_name_plural = 'User Sessions'
        indexes = [
            models.Index(fields=['user', 'is_active']),
            models.Index(fields=['session_key']),
            models.Index(fields=['ip_address', 'created_at']),
            models.Index(fields=['is_suspicious', 'risk_score']),
        ]
        ordering = ['-last_activity']
    
    def terminate(self):
        """Terminate this session"""
        self.is_active = False
        self.save()
    
    def flag_suspicious(self, reason=''):
        """Flag session as suspicious"""
        self.is_suspicious = True
        self.risk_score = min(100, self.risk_score + 25)
        self.save()
        
        # Log the security event
        AuditLog.log_event(
            action='security_violation',
            user=self.user,
            ip_address=str(self.ip_address),
            user_agent=self.user_agent[:500],
            details={'reason': reason, 'session_id': str(self.session_key)},
            session_id=str(self.session_key)
        )
    
    @classmethod
    def get_active_sessions(cls, user):
        """Get all active sessions for a user"""
        return cls.objects.filter(user=user, is_active=True)
    
    @classmethod
    def terminate_other_sessions(cls, user, current_session_key):
        """Terminate all other sessions for a user"""
        cls.objects.filter(
            user=user, 
            is_active=True
        ).exclude(
            session_key=current_session_key
        ).update(is_active=False)
    
    def __str__(self):
        return f"{self.user.username} - {self.ip_address} ({self.created_at})"

class PasswordHistory(models.Model):
    """Track password history to prevent reuse"""
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_history')
    password_hash = models.CharField(max_length=255)  # Hashed password
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'users_password_history'
        verbose_name = 'Password History'
        verbose_name_plural = 'Password History'
        indexes = [
            models.Index(fields=['user', 'created_at']),
        ]
        ordering = ['-created_at']
    
    @classmethod
    def add_password(cls, user, password_hash):
        """Add a password to history and clean old ones"""
        # Add new password
        cls.objects.create(user=user, password_hash=password_hash)
        
        # Keep only last 10 passwords
        old_passwords = cls.objects.filter(user=user)[10:]
        if old_passwords.exists():
            cls.objects.filter(
                user=user, 
                id__in=[p.id for p in old_passwords]
            ).delete()
    
    def __str__(self):
        return f"{self.user.username} - {self.created_at}"

class PasswordPolicy(models.Model):
    """Track password policy compliance for users"""
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='password_policy')
    
    # Policy enforcement
    must_change = models.BooleanField(default=False)
    last_changed = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    
    # Security metrics
    complexity_score = models.IntegerField(default=0)  # 0-100
    breached_check_date = models.DateTimeField(null=True, blank=True)
    is_breached = models.BooleanField(default=False)
    breach_count = models.IntegerField(default=0)
    
    # Change history
    change_count = models.IntegerField(default=0)
    last_failed_attempt = models.DateTimeField(null=True, blank=True)
    failed_attempts_today = models.IntegerField(default=0)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'users_password_policy'
        verbose_name = 'Password Policy'
        verbose_name_plural = 'Password Policies'
    
    def force_change(self):
        """Force user to change password"""
        self.must_change = True
        self.save()
    
    def password_changed(self, complexity_score=0):
        """Called when user changes password"""
        self.must_change = False
        self.last_changed = timezone.now()
        self.change_count += 1
        self.complexity_score = complexity_score
        self.failed_attempts_today = 0
        
        # Set expiration (90 days from now)
        self.expires_at = timezone.now() + timedelta(days=90)
        self.save()
    
    def mark_breached(self):
        """Mark password as found in breach database"""
        self.is_breached = True
        self.breach_count += 1
        self.must_change = True
        self.breached_check_date = timezone.now()
        self.save()
    
    @property
    def is_expired(self):
        """Check if password has expired"""
        return self.expires_at and timezone.now() > self.expires_at
    
    @property
    def days_until_expiry(self):
        """Calculate days until password expires"""
        if not self.expires_at:
            return None
        delta = self.expires_at - timezone.now()
        return max(0, delta.days)
    
    def __str__(self):
        return f"{self.user.username} - Password Policy"

class AuditLog(models.Model):
    """Audit log for tracking sensitive operations and security events"""
    
    ACTION_CHOICES = [
        ('login', 'User Login'),
        ('login_failed', 'Failed Login'),
        ('logout', 'User Logout'),
        ('password_change', 'Password Change'),
        ('password_reset', 'Password Reset'),
        ('email_change', 'Email Change'),
        ('profile_update', 'Profile Update'),
        ('api_key_generate', 'API Key Generated'),
        ('api_key_revoke', 'API Key Revoked'),
        ('data_export', 'Data Export'),
        ('data_deletion', 'Data Deletion'),
        ('consent_granted', 'Consent Granted'),
        ('consent_withdrawn', 'Consent Withdrawn'),
        ('account_lockout', 'Account Locked'),
        ('account_unlock', 'Account Unlocked'),
        ('session_terminated', 'Session Terminated'),
        ('subscription_change', 'Subscription Change'),
        ('admin_action', 'Admin Action'),
        ('security_violation', 'Security Violation'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='audit_logs', null=True, blank=True)
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    resource = models.CharField(max_length=255, blank=True)  # What was accessed/modified
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField(blank=True)
    details = models.JSONField(default=dict, blank=True)  # Additional context
    success = models.BooleanField(default=True)
    
    # Security context
    session_id = models.CharField(max_length=255, blank=True)
    risk_score = models.IntegerField(default=0)  # 0-100 risk assessment
    
    class Meta:
        db_table = 'users_auditlog'
        verbose_name = 'Audit Log Entry'
        verbose_name_plural = 'Audit Log Entries'
        indexes = [
            models.Index(fields=['user', 'timestamp']),
            models.Index(fields=['action', 'timestamp']),
            models.Index(fields=['ip_address', 'timestamp']),
            models.Index(fields=['success', 'timestamp']),
        ]
        ordering = ['-timestamp']
    
    @classmethod
    def log_event(cls, action, ip_address, user=None, resource='', details=None, 
                  user_agent='', success=True, session_id=''):
        """Create an audit log entry"""
        return cls.objects.create(
            user=user,
            action=action,
            resource=resource,
            ip_address=ip_address,
            user_agent=user_agent,
            details=details or {},
            success=success,
            session_id=session_id
        )
    
    def __str__(self):
        user_display = self.user.username if self.user else 'Anonymous'
        return f"{user_display} - {self.action} - {self.timestamp}"
>>>>>>> origin/main
