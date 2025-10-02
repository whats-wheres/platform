import logging
from django.utils import timezone

from .models import StripeWebhookEvent
from .services import StripeService

# Import Celery conditionally
try:
    from celery import shared_task
    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False
    # Create a dummy decorator for when Celery is not available
    def shared_task(bind=False, max_retries=0):
        def decorator(func):
            return func
        return decorator

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3)
def process_webhook_event(self, webhook_event_id):
    """Process Stripe webhook event asynchronously"""
    try:
        webhook_event = StripeWebhookEvent.objects.get(id=webhook_event_id)
        
        if webhook_event.processed:
            logger.info(f"Webhook event {webhook_event.stripe_event_id} already processed")
            return
        
        event_type = webhook_event.event_type
        event_data = webhook_event.data
        
        logger.info(f"Processing webhook event: {event_type} - {webhook_event.stripe_event_id}")
        
        # Handle different event types
        if event_type == 'customer.subscription.created':
            handle_subscription_created(event_data)
        elif event_type == 'customer.subscription.updated':
            handle_subscription_updated(event_data)
        elif event_type == 'customer.subscription.deleted':
            handle_subscription_deleted(event_data)
        elif event_type == 'invoice.payment_succeeded':
            handle_invoice_payment_succeeded(event_data)
        elif event_type == 'invoice.payment_failed':
            handle_invoice_payment_failed(event_data)
        elif event_type == 'customer.subscription.trial_will_end':
            handle_trial_will_end(event_data)
        elif event_type == 'checkout.session.completed':
            handle_checkout_session_completed(event_data)
        else:
            logger.info(f"Unhandled webhook event type: {event_type}")
        
        # Mark as processed
        webhook_event.processed = True
        webhook_event.processed_at = timezone.now()
        webhook_event.save(update_fields=['processed', 'processed_at'])
        
        logger.info(f"Successfully processed webhook event {webhook_event.stripe_event_id}")
        
    except StripeWebhookEvent.DoesNotExist:
        logger.error(f"Webhook event {webhook_event_id} not found")
        
    except Exception as e:
        logger.error(f"Error processing webhook event {webhook_event_id}: {str(e)}")
        
        # Retry the task if Celery is available
        if CELERY_AVAILABLE and hasattr(self, 'request') and self.request.retries < self.max_retries:
            logger.info(f"Retrying webhook event {webhook_event_id} (attempt {self.request.retries + 1})")
            raise self.retry(countdown=60, exc=e)
        else:
            logger.error(f"Max retries exceeded or not using Celery for webhook event {webhook_event_id}")
            # Mark as failed
            try:
                webhook_event = StripeWebhookEvent.objects.get(id=webhook_event_id)
                webhook_event.processed = True
                webhook_event.processed_at = timezone.now()
                webhook_event.error_message = str(e)
                webhook_event.save(update_fields=['processed', 'processed_at', 'error_message'])
            except:
                pass

def handle_subscription_created(event_data):
    """Handle subscription.created event"""
    subscription = event_data['object']
    subscription_id = subscription['id']
    
    try:
        StripeService.sync_subscription_from_stripe(subscription_id)
        logger.info(f"Synced new subscription: {subscription_id}")
    except Exception as e:
        logger.error(f"Failed to sync new subscription {subscription_id}: {str(e)}")
        raise

def handle_subscription_updated(event_data):
    """Handle subscription.updated event"""
    subscription = event_data['object']
    subscription_id = subscription['id']
    
    try:
        StripeService.sync_subscription_from_stripe(subscription_id)
        logger.info(f"Synced updated subscription: {subscription_id}")
    except Exception as e:
        logger.error(f"Failed to sync updated subscription {subscription_id}: {str(e)}")
        raise

def handle_subscription_deleted(event_data):
    """Handle subscription.deleted event"""
    subscription = event_data['object']
    subscription_id = subscription['id']
    
    try:
        StripeService.sync_subscription_from_stripe(subscription_id)
        logger.info(f"Synced deleted subscription: {subscription_id}")
    except Exception as e:
        logger.error(f"Failed to sync deleted subscription {subscription_id}: {str(e)}")
        raise

def handle_invoice_payment_succeeded(event_data):
    """Handle invoice.payment_succeeded event"""
    invoice = event_data['object']
    invoice_id = invoice['id']
    subscription_id = invoice.get('subscription')
    
    try:
        # Sync invoice
        StripeService.sync_invoice_from_stripe(invoice_id)
        logger.info(f"Synced successful payment for invoice: {invoice_id}")
        
        # Sync subscription if exists
        if subscription_id:
            StripeService.sync_subscription_from_stripe(subscription_id)
            logger.info(f"Synced subscription after payment: {subscription_id}")
            
    except Exception as e:
        logger.error(f"Failed to handle successful payment for invoice {invoice_id}: {str(e)}")
        raise

def handle_invoice_payment_failed(event_data):
    """Handle invoice.payment_failed event"""
    invoice = event_data['object']
    invoice_id = invoice['id']
    subscription_id = invoice.get('subscription')
    
    try:
        # Sync invoice
        StripeService.sync_invoice_from_stripe(invoice_id)
        logger.info(f"Synced failed payment for invoice: {invoice_id}")
        
        # Sync subscription if exists  
        if subscription_id:
            StripeService.sync_subscription_from_stripe(subscription_id)
            logger.info(f"Synced subscription after failed payment: {subscription_id}")
            
        # TODO: Send payment failed notification to user
        
    except Exception as e:
        logger.error(f"Failed to handle failed payment for invoice {invoice_id}: {str(e)}")
        raise

def handle_trial_will_end(event_data):
    """Handle customer.subscription.trial_will_end event"""
    subscription = event_data['object']
    subscription_id = subscription['id']
    customer_id = subscription['customer']
    
    try:
        # Sync subscription
        StripeService.sync_subscription_from_stripe(subscription_id)
        logger.info(f"Synced subscription before trial end: {subscription_id}")
        
        # TODO: Send trial ending notification to user
        
    except Exception as e:
        logger.error(f"Failed to handle trial ending for subscription {subscription_id}: {str(e)}")
        raise

def handle_checkout_session_completed(event_data):
    """Handle checkout.session.completed event"""
    session = event_data['object']
    session_id = session['id']
    subscription_id = session.get('subscription')
    customer_id = session['customer']
    
    try:
        if subscription_id:
            # Sync the new subscription
            StripeService.sync_subscription_from_stripe(subscription_id)
            logger.info(f"Synced new subscription from checkout: {subscription_id}")
        
        logger.info(f"Processed completed checkout session: {session_id}")
        
    except Exception as e:
        logger.error(f"Failed to handle completed checkout session {session_id}: {str(e)}")
        raise

def handle_webhook_event_sync(webhook_event_id):
    """Process webhook event synchronously when Celery is not available"""
    try:
        webhook_event = StripeWebhookEvent.objects.get(id=webhook_event_id)
        
        if webhook_event.processed:
            logger.info(f"Webhook event {webhook_event.stripe_event_id} already processed")
            return
        
        event_type = webhook_event.event_type
        event_data = webhook_event.data
        
        logger.info(f"Processing webhook event synchronously: {event_type} - {webhook_event.stripe_event_id}")
        
        # Handle different event types
        if event_type == 'customer.subscription.created':
            handle_subscription_created(event_data)
        elif event_type == 'customer.subscription.updated':
            handle_subscription_updated(event_data)
        elif event_type == 'customer.subscription.deleted':
            handle_subscription_deleted(event_data)
        elif event_type == 'invoice.payment_succeeded':
            handle_invoice_payment_succeeded(event_data)
        elif event_type == 'invoice.payment_failed':
            handle_invoice_payment_failed(event_data)
        elif event_type == 'customer.subscription.trial_will_end':
            handle_trial_will_end(event_data)
        elif event_type == 'checkout.session.completed':
            handle_checkout_session_completed(event_data)
        else:
            logger.info(f"Unhandled webhook event type: {event_type}")
        
        # Mark as processed
        webhook_event.processed = True
        webhook_event.processed_at = timezone.now()
        webhook_event.save(update_fields=['processed', 'processed_at'])
        
        logger.info(f"Successfully processed webhook event {webhook_event.stripe_event_id}")
        
    except StripeWebhookEvent.DoesNotExist:
        logger.error(f"Webhook event {webhook_event_id} not found")
        
    except Exception as e:
        logger.error(f"Error processing webhook event {webhook_event_id}: {str(e)}")
        # Mark as failed
        try:
            webhook_event = StripeWebhookEvent.objects.get(id=webhook_event_id)
            webhook_event.processed = True
            webhook_event.processed_at = timezone.now()
            webhook_event.error_message = str(e)
            webhook_event.save(update_fields=['processed', 'processed_at', 'error_message'])
        except:
            pass