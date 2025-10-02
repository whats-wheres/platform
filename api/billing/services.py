import stripe
import logging
from django.conf import settings
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import datetime
from typing import Optional, Dict, Any

from .models import (
    StripeCustomer, StripeSubscription, StripeProduct, StripePrice,
    StripePaymentMethod, StripeInvoice
)

logger = logging.getLogger(__name__)

# Configure Stripe
stripe.api_key = settings.STRIPE_SECRET_KEY

class StripeService:
    """Centralized service for Stripe API interactions"""
    
    @staticmethod
    def create_customer(user: User) -> StripeCustomer:
        """Create a Stripe customer and local record"""
        try:
            # Create Stripe customer
            stripe_customer = stripe.Customer.create(
                email=user.email,
                name=f"{user.first_name} {user.last_name}".strip(),
                metadata={
                    'user_id': user.id,
                    'username': user.username
                }
            )
            
            # Create local record
            customer = StripeCustomer.objects.create(
                user=user,
                stripe_customer_id=stripe_customer.id,
                email=user.email,
                name=f"{user.first_name} {user.last_name}".strip()
            )
            
            # Update user profile
            user.profile.stripe_customer_id = stripe_customer.id
            user.profile.save(update_fields=['stripe_customer_id'])
            
            logger.info(f"Created Stripe customer for user {user.username}: {stripe_customer.id}")
            return customer
            
        except stripe.error.StripeError as e:
            logger.error(f"Failed to create Stripe customer for user {user.username}: {str(e)}")
            raise
    
    @staticmethod
    def get_or_create_customer(user: User) -> StripeCustomer:
        """Get existing customer or create new one"""
        try:
            return StripeCustomer.objects.get(user=user)
        except StripeCustomer.DoesNotExist:
            return StripeService.create_customer(user)
    
    @staticmethod
    def create_checkout_session(
        user: User, 
        price_id: str, 
        success_url: str, 
        cancel_url: str,
        trial_days: Optional[int] = None
    ) -> Dict[str, Any]:
        """Create Stripe Checkout session for subscription"""
        try:
            customer = StripeService.get_or_create_customer(user)
            
            session_params = {
                'customer': customer.stripe_customer_id,
                'payment_method_types': ['card'],
                'line_items': [{
                    'price': price_id,
                    'quantity': 1,
                }],
                'mode': 'subscription',
                'success_url': success_url,
                'cancel_url': cancel_url,
                'metadata': {
                    'user_id': user.id,
                    'username': user.username
                }
            }
            
            # Add trial period if specified
            if trial_days:
                session_params['subscription_data'] = {
                    'trial_period_days': trial_days
                }
            
            session = stripe.checkout.Session.create(**session_params)
            
            logger.info(f"Created checkout session for user {user.username}: {session.id}")
            return {
                'checkout_url': session.url,
                'session_id': session.id
            }
            
        except stripe.error.StripeError as e:
            logger.error(f"Failed to create checkout session for user {user.username}: {str(e)}")
            raise
    
    @staticmethod
    def create_customer_portal_session(user: User, return_url: str) -> Dict[str, Any]:
        """Create Stripe Customer Portal session"""
        try:
            customer = StripeService.get_or_create_customer(user)
            
            session = stripe.billing_portal.Session.create(
                customer=customer.stripe_customer_id,
                return_url=return_url,
            )
            
            logger.info(f"Created customer portal session for user {user.username}")
            return {
                'portal_url': session.url
            }
            
        except stripe.error.StripeError as e:
            logger.error(f"Failed to create customer portal session for user {user.username}: {str(e)}")
            raise
    
    @staticmethod
    def sync_subscription_from_stripe(stripe_subscription_id: str) -> StripeSubscription:
        """Sync subscription data from Stripe"""
        try:
            # Fetch from Stripe
            stripe_sub = stripe.Subscription.retrieve(stripe_subscription_id)
            
            # Get customer
            customer = StripeCustomer.objects.get(
                stripe_customer_id=stripe_sub.customer
            )
            
            # Get product and price
            price_id = stripe_sub['items']['data'][0]['price']['id']
            product_id = stripe_sub['items']['data'][0]['price']['product']
            
            product = StripeProduct.objects.get(stripe_product_id=product_id)
            price = StripePrice.objects.get(stripe_price_id=price_id)
            
            # Convert timestamps
            current_period_start = datetime.fromtimestamp(
                stripe_sub.current_period_start, tz=timezone.utc
            )
            current_period_end = datetime.fromtimestamp(
                stripe_sub.current_period_end, tz=timezone.utc
            )
            
            trial_start = None
            trial_end = None
            if stripe_sub.trial_start:
                trial_start = datetime.fromtimestamp(stripe_sub.trial_start, tz=timezone.utc)
            if stripe_sub.trial_end:
                trial_end = datetime.fromtimestamp(stripe_sub.trial_end, tz=timezone.utc)
            
            # Update or create subscription
            subscription, created = StripeSubscription.objects.update_or_create(
                stripe_subscription_id=stripe_subscription_id,
                defaults={
                    'customer': customer,
                    'product': product,
                    'price': price,
                    'status': stripe_sub.status,
                    'current_period_start': current_period_start,
                    'current_period_end': current_period_end,
                    'trial_start': trial_start,
                    'trial_end': trial_end,
                    'cancel_at_period_end': stripe_sub.cancel_at_period_end,
                    'canceled_at': datetime.fromtimestamp(
                        stripe_sub.canceled_at, tz=timezone.utc
                    ) if stripe_sub.canceled_at else None,
                    'metadata': stripe_sub.metadata or {}
                }
            )
            
            # Update user profile
            customer.user.profile.stripe_subscription_id = stripe_subscription_id
            customer.user.profile.subscription_tier = product.tier
            customer.user.profile.subscription_expires = current_period_end
            customer.user.profile.save(update_fields=[
                'stripe_subscription_id', 'subscription_tier', 'subscription_expires'
            ])
            
            logger.info(f"Synced subscription {stripe_subscription_id} for user {customer.user.username}")
            return subscription
            
        except stripe.error.StripeError as e:
            logger.error(f"Failed to sync subscription {stripe_subscription_id}: {str(e)}")
            raise
        except (StripeCustomer.DoesNotExist, StripeProduct.DoesNotExist, StripePrice.DoesNotExist) as e:
            logger.error(f"Missing local data for subscription {stripe_subscription_id}: {str(e)}")
            raise
    
    @staticmethod
    def cancel_subscription(user: User, at_period_end: bool = True) -> Dict[str, Any]:
        """Cancel user's subscription"""
        try:
            if not user.profile.stripe_subscription_id:
                raise ValueError("User has no active subscription")
            
            if at_period_end:
                # Cancel at period end
                subscription = stripe.Subscription.modify(
                    user.profile.stripe_subscription_id,
                    cancel_at_period_end=True
                )
            else:
                # Cancel immediately
                subscription = stripe.Subscription.delete(
                    user.profile.stripe_subscription_id
                )
            
            # Sync local data
            StripeService.sync_subscription_from_stripe(subscription.id)
            
            logger.info(f"Canceled subscription for user {user.username}")
            return {
                'canceled': True,
                'at_period_end': at_period_end,
                'period_end': subscription.current_period_end
            }
            
        except stripe.error.StripeError as e:
            logger.error(f"Failed to cancel subscription for user {user.username}: {str(e)}")
            raise
    
    @staticmethod
    def sync_invoice_from_stripe(stripe_invoice_id: str) -> StripeInvoice:
        """Sync invoice data from Stripe"""
        try:
            # Fetch from Stripe
            stripe_inv = stripe.Invoice.retrieve(stripe_invoice_id)
            
            # Get customer
            customer = StripeCustomer.objects.get(
                stripe_customer_id=stripe_inv.customer
            )
            
            # Get subscription if exists
            subscription = None
            if stripe_inv.subscription:
                try:
                    subscription = StripeSubscription.objects.get(
                        stripe_subscription_id=stripe_inv.subscription
                    )
                except StripeSubscription.DoesNotExist:
                    # Sync subscription first
                    subscription = StripeService.sync_subscription_from_stripe(
                        stripe_inv.subscription
                    )
            
            # Convert timestamps
            created = datetime.fromtimestamp(stripe_inv.created, tz=timezone.utc)
            period_start = datetime.fromtimestamp(stripe_inv.period_start, tz=timezone.utc)
            period_end = datetime.fromtimestamp(stripe_inv.period_end, tz=timezone.utc)
            
            due_date = None
            if stripe_inv.due_date:
                due_date = datetime.fromtimestamp(stripe_inv.due_date, tz=timezone.utc)
            
            paid_at = None
            if stripe_inv.status_transitions and stripe_inv.status_transitions.paid_at:
                paid_at = datetime.fromtimestamp(
                    stripe_inv.status_transitions.paid_at, tz=timezone.utc
                )
            
            # Update or create invoice
            invoice, created_new = StripeInvoice.objects.update_or_create(
                stripe_invoice_id=stripe_invoice_id,
                defaults={
                    'customer': customer,
                    'subscription': subscription,
                    'status': stripe_inv.status,
                    'amount_due': stripe_inv.amount_due,
                    'amount_paid': stripe_inv.amount_paid,
                    'currency': stripe_inv.currency,
                    'period_start': period_start,
                    'period_end': period_end,
                    'hosted_invoice_url': stripe_inv.hosted_invoice_url or '',
                    'invoice_pdf': stripe_inv.invoice_pdf or '',
                    'created': created,
                    'due_date': due_date,
                    'paid_at': paid_at,
                    'metadata': stripe_inv.metadata or {}
                }
            )
            
            logger.info(f"Synced invoice {stripe_invoice_id} for user {customer.user.username}")
            return invoice
            
        except stripe.error.StripeError as e:
            logger.error(f"Failed to sync invoice {stripe_invoice_id}: {str(e)}")
            raise
        except StripeCustomer.DoesNotExist as e:
            logger.error(f"Missing customer for invoice {stripe_invoice_id}: {str(e)}")
            raise
    
    @staticmethod
    def sync_payment_methods(user: User) -> int:
        """Sync user's payment methods from Stripe"""
        try:
            customer = StripeService.get_or_create_customer(user)
            
            # Get payment methods from Stripe
            payment_methods = stripe.PaymentMethod.list(
                customer=customer.stripe_customer_id,
                type='card'
            )
            
            synced_count = 0
            for pm in payment_methods.data:
                card = pm.card
                
                StripePaymentMethod.objects.update_or_create(
                    stripe_payment_method_id=pm.id,
                    defaults={
                        'customer': customer,
                        'type': pm.type,
                        'card_brand': card.brand,
                        'card_last4': card.last4,
                        'card_exp_month': card.exp_month,
                        'card_exp_year': card.exp_year,
                    }
                )
                synced_count += 1
            
            logger.info(f"Synced {synced_count} payment methods for user {user.username}")
            return synced_count
            
        except stripe.error.StripeError as e:
            logger.error(f"Failed to sync payment methods for user {user.username}: {str(e)}")
            raise