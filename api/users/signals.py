from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
<<<<<<< HEAD
from .models import UserProfile

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Create UserProfile when User is created"""
    if created:
        UserProfile.objects.create(user=instance)
=======
from .models import (
    UserProfile, 
    CommunicationPreferences, 
    MFAConfiguration, 
    PasswordPolicy
)

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Create UserProfile and related models when User is created"""
    if created:
        # Create UserProfile
        profile = UserProfile.objects.create(user=instance)
        
        # Create Communication Preferences with secure defaults
        CommunicationPreferences.objects.create(
            user=instance,
            email_enabled=True,
            sms_enabled=False,
            push_enabled=False,
            security_alerts=True,
            product_updates=True,
            marketing=False,  # Default to opt-out for marketing
            newsletter=False,
            usage_reports=True,
            billing_notifications=True,
            digest_frequency='weekly'
        )
        
        # Create MFA Configuration (disabled by default)
        MFAConfiguration.objects.create(
            user=instance,
            mfa_enabled=False,
            require_mfa_for_admin=True,
            require_mfa_for_api=False
        )
        
        # Create Password Policy
        PasswordPolicy.objects.create(
            user=instance,
            complexity_score=0,
            change_count=0
        )
>>>>>>> origin/main

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """Save UserProfile when User is saved"""
    if hasattr(instance, 'profile'):
        instance.profile.save()