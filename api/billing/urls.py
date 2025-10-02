from django.urls import path
from . import views

app_name = 'billing'

urlpatterns = [
    # Product and pricing endpoints
    path('products/', views.list_products, name='list_products'),
    
    # Subscription management
    path('checkout/create-session/', views.create_checkout_session, name='create_checkout_session'),
    path('portal/create-session/', views.create_portal_session, name='create_portal_session'),
    path('subscription/status/', views.subscription_status, name='subscription_status'),
    path('subscription/cancel/', views.cancel_subscription, name='cancel_subscription'),
    
    # Payment methods
    path('payment-methods/sync/', views.sync_payment_methods, name='sync_payment_methods'),
    
    # Webhooks
    path('webhooks/stripe/', views.stripe_webhook, name='stripe_webhook'),
]