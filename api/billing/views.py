import json
import logging
import stripe
from django.conf import settings
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .services import StripeService
from .models import StripeProduct, StripePrice, StripeWebhookEvent
# Import tasks conditionally for webhook processing
try:
    from .tasks import process_webhook_event
    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False

logger = logging.getLogger(__name__)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def list_products(request):
    """List available subscription products"""
    try:
        products = StripeProduct.objects.filter(active=True).prefetch_related('prices')
        data = []
        
        for product in products:
            product_data = {
                'id': product.stripe_product_id,
                'name': product.name,
                'description': product.description,
                'tier': product.tier,
                'features': product.features,
                'prices': []
            }
            
            for price in product.prices.filter(active=True):
                product_data['prices'].append({
                    'id': price.stripe_price_id,
                    'amount': price.amount,
                    'currency': price.currency,
                    'interval': price.interval,
                    'interval_count': price.interval_count
                })
            
            data.append(product_data)
        
        return Response(data, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error listing products: {str(e)}")
        return Response(
            {'error': 'Failed to fetch products'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_checkout_session(request):
    """Create Stripe Checkout session for subscription"""
    try:
        price_id = request.data.get('price_id')
        success_url = request.data.get('success_url', f"{settings.FRONTEND_URL}/billing/success")
        cancel_url = request.data.get('cancel_url', f"{settings.FRONTEND_URL}/billing/cancel")
        trial_days = request.data.get('trial_days')
        
        if not price_id:
            return Response(
                {'error': 'price_id is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Validate price exists
        try:
            price = StripePrice.objects.get(stripe_price_id=price_id, active=True)
        except StripePrice.DoesNotExist:
            return Response(
                {'error': 'Invalid price_id'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session_data = StripeService.create_checkout_session(
            user=request.user,
            price_id=price_id,
            success_url=success_url,
            cancel_url=cancel_url,
            trial_days=trial_days
        )
        
        return Response(session_data, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error creating checkout session for user {request.user.username}: {str(e)}")
        return Response(
            {'error': 'Failed to create checkout session'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_portal_session(request):
    """Create Stripe Customer Portal session"""
    try:
        return_url = request.data.get('return_url', f"{settings.FRONTEND_URL}/dashboard")
        
        session_data = StripeService.create_customer_portal_session(
            user=request.user,
            return_url=return_url
        )
        
        return Response(session_data, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error creating portal session for user {request.user.username}: {str(e)}")
        return Response(
            {'error': 'Failed to create portal session'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def cancel_subscription(request):
    """Cancel user's subscription"""
    try:
        at_period_end = request.data.get('at_period_end', True)
        
        if not request.user.profile.stripe_subscription_id:
            return Response(
                {'error': 'No active subscription found'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        result = StripeService.cancel_subscription(
            user=request.user,
            at_period_end=at_period_end
        )
        
        return Response(result, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error canceling subscription for user {request.user.username}: {str(e)}")
        return Response(
            {'error': 'Failed to cancel subscription'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def subscription_status(request):
    """Get user's current subscription status"""
    try:
        user_profile = request.user.profile
        
        data = {
            'tier': user_profile.subscription_tier,
            'active': user_profile.subscription_active,
            'expires': user_profile.subscription_expires,
            'stripe_customer_id': user_profile.stripe_customer_id,
            'stripe_subscription_id': user_profile.stripe_subscription_id,
            'usage': {
                'search_percentage': user_profile.get_usage_percentage('search'),
                'api_percentage': user_profile.get_usage_percentage('api'),
                'has_exceeded_limits': user_profile.has_exceeded_limits()
            }
        }
        
        # Get subscription details if exists
        if user_profile.stripe_subscription_id:
            try:
                from .models import StripeSubscription
                subscription = StripeSubscription.objects.get(
                    stripe_subscription_id=user_profile.stripe_subscription_id
                )
                data['subscription'] = {
                    'status': subscription.status,
                    'current_period_start': subscription.current_period_start,
                    'current_period_end': subscription.current_period_end,
                    'cancel_at_period_end': subscription.cancel_at_period_end,
                    'trial_start': subscription.trial_start,
                    'trial_end': subscription.trial_end,
                    'product_name': subscription.product.name if subscription.product else None,
                    'price_amount': subscription.price.amount if subscription.price else None,
                    'price_interval': subscription.price.interval if subscription.price else None
                }
            except StripeSubscription.DoesNotExist:
                pass
        
        return Response(data, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error getting subscription status for user {request.user.username}: {str(e)}")
        return Response(
            {'error': 'Failed to get subscription status'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@csrf_exempt
@require_http_methods(["POST"])
def stripe_webhook(request):
    """Handle Stripe webhook events"""
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    
    try:
        # Verify webhook signature
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
        
        # Store webhook event
        webhook_event = StripeWebhookEvent.objects.create(
            stripe_event_id=event['id'],
            event_type=event['type'],
            data=event['data'],
            processed=False
        )
        
        # Process webhook asynchronously if Celery is available
        if CELERY_AVAILABLE:
            process_webhook_event.delay(webhook_event.id)
        else:
            # Process synchronously in development
            from .tasks import handle_webhook_event_sync
            handle_webhook_event_sync(webhook_event.id)
        
        logger.info(f"Webhook event {event['id']} queued for processing")
        return HttpResponse(status=200)
        
    except ValueError as e:
        logger.error(f"Invalid payload in webhook: {str(e)}")
        return HttpResponse(status=400)
        
    except stripe.error.SignatureVerificationError as e:
        logger.error(f"Invalid signature in webhook: {str(e)}")
        return HttpResponse(status=400)
        
    except Exception as e:
        logger.error(f"Error processing webhook: {str(e)}")
        return HttpResponse(status=500)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def sync_payment_methods(request):
    """Sync user's payment methods from Stripe"""
    try:
        count = StripeService.sync_payment_methods(request.user)
        return Response(
            {'synced_count': count}, 
            status=status.HTTP_200_OK
        )
        
    except Exception as e:
        logger.error(f"Error syncing payment methods for user {request.user.username}: {str(e)}")
        return Response(
            {'error': 'Failed to sync payment methods'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
