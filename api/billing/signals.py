from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .services import StripeService
import logging

logger = logging.getLogger(__name__)

@receiver(post_save, sender=User)
def create_stripe_customer_on_email_verification(sender, instance, **kwargs):
    """Create Stripe customer when user verifies email"""
    # Only create Stripe customer for verified users to avoid unnecessary customers
    if (hasattr(instance, 'profile') and 
        instance.profile.email_verified and 
        not instance.profile.stripe_customer_id):
        
        try:
            StripeService.create_customer(instance)
            logger.info(f"Created Stripe customer for verified user: {instance.username}")
        except Exception as e:
            logger.error(f"Failed to create Stripe customer for user {instance.username}: {str(e)}")
            # Don't raise exception to avoid breaking user workflow