from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import datetime, timedelta
import uuid

class StripeProduct(models.Model):
    """Stripe product information"""
    stripe_product_id = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    
    # Tier mapping
    tier = models.CharField(max_length=20, choices=[
        ('free', 'Free'),
        ('pro', 'Pro'),
        ('enterprise', 'Enterprise')
    ])
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'billing_stripe_product'
        verbose_name = 'Stripe Product'
        verbose_name_plural = 'Stripe Products'
    
    def __str__(self):
        return f"{self.name} ({self.tier})"

class StripePrice(models.Model):
    """Stripe price information for products"""
    stripe_price_id = models.CharField(max_length=100, unique=True)
    product = models.ForeignKey(StripeProduct, on_delete=models.CASCADE, related_name='prices')
    
    # Pricing details
    unit_amount = models.IntegerField()  # Amount in cents
    currency = models.CharField(max_length=3, default='usd')
    
    # Billing details
    billing_scheme = models.CharField(max_length=20, default='per_unit')
    interval = models.CharField(max_length=10, choices=[
        ('month', 'Monthly'),
        ('year', 'Yearly')
    ])
    interval_count = models.IntegerField(default=1)
    
    # Usage-based billing
    usage_type = models.CharField(max_length=20, choices=[
        ('licensed', 'Licensed'),
        ('metered', 'Metered')
    ], default='licensed')
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'billing_stripe_price'
        verbose_name = 'Stripe Price'
        verbose_name_plural = 'Stripe Prices'
    
    def __str__(self):
        return f"{self.product.name} - ${self.unit_amount/100}/{self.interval}"
    
    @property
    def amount_display(self):
        """Display amount in dollars"""
        return self.unit_amount / 100

class StripeCustomer(models.Model):
    """Link Django users to Stripe customers"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='stripe_customer')
    stripe_customer_id = models.CharField(max_length=100, unique=True)
    
    # Customer details
    email = models.EmailField()
    name = models.CharField(max_length=255, blank=True)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'billing_stripe_customer'
        verbose_name = 'Stripe Customer'
        verbose_name_plural = 'Stripe Customers'
    
    def __str__(self):
        return f"{self.user.username} ({self.stripe_customer_id})"

class StripeSubscription(models.Model):
    """Track Stripe subscription data"""
    
    STATUS_CHOICES = [
        ('incomplete', 'Incomplete'),
        ('incomplete_expired', 'Incomplete Expired'),
        ('trialing', 'Trialing'),
        ('active', 'Active'),
        ('past_due', 'Past Due'),
        ('canceled', 'Canceled'),
        ('unpaid', 'Unpaid'),
        ('paused', 'Paused'),
    ]
    
    stripe_subscription_id = models.CharField(max_length=100, unique=True)
    customer = models.ForeignKey(StripeCustomer, on_delete=models.CASCADE, related_name='subscriptions')
    product = models.ForeignKey(StripeProduct, on_delete=models.CASCADE)
    price = models.ForeignKey(StripePrice, on_delete=models.CASCADE)
    
    # Subscription status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    
    # Billing periods
    current_period_start = models.DateTimeField()
    current_period_end = models.DateTimeField()
    
    # Trial information
    trial_start = models.DateTimeField(null=True, blank=True)
    trial_end = models.DateTimeField(null=True, blank=True)
    
    # Cancellation
    cancel_at_period_end = models.BooleanField(default=False)
    canceled_at = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'billing_stripe_subscription'
        verbose_name = 'Stripe Subscription'
        verbose_name_plural = 'Stripe Subscriptions'
    
    def __str__(self):
        return f"{self.customer.user.username} - {self.product.name} ({self.status})"
    
    @property
    def is_active(self):
        """Check if subscription is currently active"""
        return self.status in ['active', 'trialing']
    
    @property
    def is_trialing(self):
        """Check if subscription is in trial period"""
        if not self.trial_end:
            return False
        return timezone.now() < self.trial_end
    
    @property
    def days_until_renewal(self):
        """Calculate days until next billing cycle"""
        if not self.current_period_end:
            return 0
        delta = self.current_period_end - timezone.now()
        return max(0, delta.days)

class StripePaymentMethod(models.Model):
    """Store user payment methods"""
    
    TYPE_CHOICES = [
        ('card', 'Card'),
        ('bank_account', 'Bank Account'),
        ('sepa_debit', 'SEPA Debit'),
    ]
    
    stripe_payment_method_id = models.CharField(max_length=100, unique=True)
    customer = models.ForeignKey(StripeCustomer, on_delete=models.CASCADE, related_name='payment_methods')
    
    # Payment method details
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    
    # Card details (when type='card')
    card_brand = models.CharField(max_length=20, blank=True)
    card_last4 = models.CharField(max_length=4, blank=True)
    card_exp_month = models.IntegerField(null=True, blank=True)
    card_exp_year = models.IntegerField(null=True, blank=True)
    
    # Status
    is_default = models.BooleanField(default=False)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'billing_stripe_payment_method'
        verbose_name = 'Stripe Payment Method'
        verbose_name_plural = 'Stripe Payment Methods'
    
    def __str__(self):
        if self.type == 'card':
            return f"{self.card_brand} ****{self.card_last4}"
        return f"{self.type} - {self.stripe_payment_method_id}"

class StripeInvoice(models.Model):
    """Track Stripe invoices"""
    
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('open', 'Open'),
        ('paid', 'Paid'),
        ('void', 'Void'),
        ('uncollectible', 'Uncollectible'),
    ]
    
    stripe_invoice_id = models.CharField(max_length=100, unique=True)
    customer = models.ForeignKey(StripeCustomer, on_delete=models.CASCADE, related_name='invoices')
    subscription = models.ForeignKey(StripeSubscription, on_delete=models.CASCADE, null=True, blank=True, related_name='invoices')
    
    # Invoice details
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    amount_due = models.IntegerField()  # Amount in cents
    amount_paid = models.IntegerField(default=0)  # Amount in cents
    currency = models.CharField(max_length=3, default='usd')
    
    # Billing period
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    
    # Invoice URLs
    hosted_invoice_url = models.URLField(blank=True)
    invoice_pdf = models.URLField(blank=True)
    
    # Dates
    created = models.DateTimeField()  # Stripe creation date
    due_date = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'billing_stripe_invoice'
        verbose_name = 'Stripe Invoice'
        verbose_name_plural = 'Stripe Invoices'
        ordering = ['-created']
    
    def __str__(self):
        return f"Invoice {self.stripe_invoice_id} - ${self.amount_due/100}"
    
    @property
    def amount_due_display(self):
        """Display amount due in dollars"""
        return self.amount_due / 100
    
    @property
    def amount_paid_display(self):
        """Display amount paid in dollars"""
        return self.amount_paid / 100

class StripeWebhookEvent(models.Model):
    """Log Stripe webhook events for debugging and audit"""
    
    stripe_event_id = models.CharField(max_length=100, unique=True)
    event_type = models.CharField(max_length=100)
    
    # Event data
    data = models.JSONField()
    processed = models.BooleanField(default=False)
    
    # Processing details
    processed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    retry_count = models.IntegerField(default=0)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'billing_stripe_webhook_event'
        verbose_name = 'Stripe Webhook Event'
        verbose_name_plural = 'Stripe Webhook Events'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.event_type} - {self.stripe_event_id}"
    
    def mark_processed(self):
        """Mark event as successfully processed"""
        self.processed = True
        self.processed_at = timezone.now()
        self.save(update_fields=['processed', 'processed_at'])
    
    def mark_error(self, error_message):
        """Mark event as failed with error message"""
        self.error_message = error_message
        self.retry_count += 1
        self.save(update_fields=['error_message', 'retry_count'])
