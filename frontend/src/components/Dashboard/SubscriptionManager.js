import React, { useState, useEffect } from 'react';
import { loadStripe } from '@stripe/stripe-js';
import billingService from '../../services/billingService';

const stripePromise = loadStripe(process.env.REACT_APP_STRIPE_PUBLISHABLE_KEY || 'pk_test_51OqF7JBz5v0L3X4H3nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4');

const SubscriptionManager = ({ userProfile, onUpdate }) => {
  const [loading, setLoading] = useState(false);
  const [products, setProducts] = useState([]);
  const [subscriptionData, setSubscriptionData] = useState(null);
  const [error, setError] = useState(null);

  const tiers = [
    {
      id: 'free',
      name: 'Free',
      price: '$0',
      period: '/month',
      description: 'Perfect for getting started',
      features: [
        '100 searches per month',
        'Basic dataset access',
        'Community support',
        'Standard search filters'
      ],
      limitations: [
        'No API access',
        'Limited export formats',
        'No priority support'
      ]
    },
    {
      id: 'pro',
      name: 'Pro',
      price: '$29',
      period: '/month',
      description: 'Best for professionals and small teams',
      features: [
        'Unlimited searches',
        '10,000 API calls per month',
        'All export formats',
        'Priority support',
        'Advanced filtering',
        'Custom integrations'
      ],
      limitations: [
        'API rate limits apply'
      ],
      popular: true
    },
    {
      id: 'enterprise',
      name: 'Enterprise',
      price: '$299',
      period: '/month',
      description: 'For large organizations and high-volume usage',
      features: [
        'Unlimited searches',
        '100,000 API calls per month',
        'Dedicated support',
        'Custom data sources',
        'White-label options',
        'SLA guarantees',
        'Advanced analytics',
        'Custom integrations'
      ],
      limitations: []
    }
  ];

  const currentTier = subscriptionData?.tier || userProfile?.subscription_tier || 'free';
  const isActive = subscriptionData?.active ?? userProfile?.subscription_active ?? true;

  // Fetch products and subscription data
  useEffect(() => {
    const fetchData = async () => {
      try {
        const [productsResponse, subscriptionResponse] = await Promise.all([
          billingService.getProducts(),
          billingService.getSubscriptionStatus()
        ]);
        
        setProducts(productsResponse);
        setSubscriptionData(subscriptionResponse);
      } catch (error) {
        console.error('Error fetching billing data:', error);
        setError('Failed to load billing information');
      }
    };

    fetchData();
  }, []);

  // Update tiers with real product data
  const getUpdatedTiers = () => {
    const defaultTiers = tiers.slice(); // Keep free tier as default
    
    // Add real products from backend
    products.forEach(product => {
      const existingTierIndex = defaultTiers.findIndex(t => t.id === product.tier);
      if (existingTierIndex > -1 && product.prices.length > 0) {
        const price = product.prices[0]; // Use first price for now
        defaultTiers[existingTierIndex] = {
          ...defaultTiers[existingTierIndex],
          price: `$${(price.amount / 100).toFixed(2)}`,
          period: `/${price.interval}`,
          description: product.description || defaultTiers[existingTierIndex].description,
          stripeProductId: product.id,
          stripePriceId: price.id,
          features: product.features || defaultTiers[existingTierIndex].features
        };
      }
    });

    return defaultTiers;
  };

  const handleUpgrade = async (newTier) => {
    if (newTier === currentTier) return;
    
    setLoading(true);
    setError(null);
    
    try {
      const updatedTiers = getUpdatedTiers();
      const selectedTier = updatedTiers.find(t => t.id === newTier);
      
      if (!selectedTier?.stripePriceId) {
        throw new Error('No pricing information available for this plan');
      }

      // Create Stripe Checkout session
      const checkoutData = await billingService.createCheckoutSession(
        selectedTier.stripePriceId,
        {
          successUrl: `${window.location.origin}/dashboard?payment=success&tier=${newTier}`,
          cancelUrl: `${window.location.origin}/dashboard?payment=cancelled`
        }
      );

      // Redirect to Stripe Checkout
      const stripe = await stripePromise;
      window.location.href = checkoutData.checkout_url;
      
    } catch (error) {
      console.error('Upgrade failed:', error);
      setError(error.message || 'Failed to start checkout process');
    } finally {
      setLoading(false);
    }
  };

  const handleManageBilling = async () => {
    setLoading(true);
    setError(null);
    
    try {
      const portalData = await billingService.createPortalSession();
      window.location.href = portalData.portal_url;
    } catch (error) {
      console.error('Failed to open billing portal:', error);
      setError('Failed to open billing portal');
      setLoading(false);
    }
  };

  const getTierIndex = (tier) => {
    return tiers.findIndex(t => t.id === tier);
  };

  const canUpgrade = (tier) => {
    return getTierIndex(tier) > getTierIndex(currentTier);
  };

  const canDowngrade = (tier) => {
    return getTierIndex(tier) < getTierIndex(currentTier);
  };

  const updatedTiers = getUpdatedTiers();

  return (
    <div className="space-y-6">
      {/* Error Message */}
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <div className="flex items-center">
            <span className="text-red-500 text-xl mr-2">⚠️</span>
            <div>
              <h4 className="font-medium text-red-800">Error</h4>
              <p className="text-sm text-red-700">{error}</p>
            </div>
          </div>
        </div>
      )}

      {/* Current Subscription Status */}
      <div className="bg-white rounded-lg shadow border p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900">Current Subscription</h3>
          <div className={`px-3 py-1 rounded-full text-sm font-medium ${
            isActive ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
          }`}>
            {isActive ? 'Active' : 'Inactive'}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div>
            <div className="text-3xl font-bold text-gray-900">
              {updatedTiers.find(t => t.id === currentTier)?.name || 'Unknown'}
            </div>
            <div className="text-lg text-gray-600">
              {updatedTiers.find(t => t.id === currentTier)?.price || '$0'}
              {updatedTiers.find(t => t.id === currentTier)?.period || '/month'}
            </div>
          </div>

          <div>
            <div className="text-sm font-medium text-gray-700 mb-2">Usage This Month</div>
            <div className="space-y-1 text-sm text-gray-600">
              {subscriptionData?.usage && (
                <>
                  <div>Search Usage: {subscriptionData.usage.search_percentage.toFixed(1)}%</div>
                  <div>API Usage: {subscriptionData.usage.api_percentage.toFixed(1)}%</div>
                  {subscriptionData.usage.has_exceeded_limits && (
                    <div className="text-red-600 font-medium">⚠️ Usage limits exceeded</div>
                  )}
                </>
              )}
            </div>
          </div>

          <div>
            <div className="text-sm font-medium text-gray-700 mb-2">Subscription Details</div>
            <div className="space-y-1 text-sm text-gray-600">
              {subscriptionData?.expires && (
                <div>Expires: {new Date(subscriptionData.expires).toLocaleDateString()}</div>
              )}
              {subscriptionData?.subscription && (
                <>
                  <div>Status: {subscriptionData.subscription.status}</div>
                  <div>Auto-renewal: {subscriptionData.subscription.cancel_at_period_end ? 'Disabled' : 'Enabled'}</div>
                </>
              )}
            </div>
          </div>
        </div>

        {!isActive && currentTier !== 'free' && (
          <div className="mt-4 p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
            <div className="flex items-center">
              <span className="text-yellow-500 text-xl mr-2">⚠️</span>
              <div>
                <h4 className="font-medium text-yellow-800">Subscription Expired</h4>
                <p className="text-sm text-yellow-700">
                  Your subscription has expired. Renew to continue accessing premium features.
                </p>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Available Plans */}
      <div className="bg-white rounded-lg shadow border p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-6">Available Plans</h3>
        
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {updatedTiers.map((tier) => (
            <div
              key={tier.id}
              className={`border rounded-lg p-6 relative ${
                tier.id === currentTier 
                  ? 'border-blue-500 bg-blue-50' 
                  : 'border-gray-200 hover:border-gray-300'
              } ${tier.popular ? 'ring-2 ring-blue-500' : ''}`}
            >
              {tier.popular && (
                <div className="absolute -top-3 left-1/2 transform -translate-x-1/2">
                  <span className="bg-blue-500 text-white px-3 py-1 text-xs font-medium rounded-full">
                    Most Popular
                  </span>
                </div>
              )}

              {tier.id === currentTier && (
                <div className="absolute -top-3 right-4">
                  <span className="bg-green-500 text-white px-3 py-1 text-xs font-medium rounded-full">
                    Current Plan
                  </span>
                </div>
              )}

              <div className="text-center mb-6">
                <h4 className="text-xl font-bold text-gray-900">{tier.name}</h4>
                <div className="mt-2">
                  <span className="text-3xl font-bold text-gray-900">{tier.price}</span>
                  <span className="text-gray-600">{tier.period}</span>
                </div>
                <p className="text-sm text-gray-600 mt-2">{tier.description}</p>
              </div>

              <div className="space-y-4 mb-6">
                <div>
                  <h5 className="font-medium text-gray-900 mb-2">Features:</h5>
                  <ul className="space-y-1">
                    {tier.features.map((feature, index) => (
                      <li key={index} className="text-sm text-gray-600 flex items-center">
                        <span className="text-green-500 mr-2">✓</span>
                        {feature}
                      </li>
                    ))}
                  </ul>
                </div>

                {tier.limitations.length > 0 && (
                  <div>
                    <h5 className="font-medium text-gray-900 mb-2">Limitations:</h5>
                    <ul className="space-y-1">
                      {tier.limitations.map((limitation, index) => (
                        <li key={index} className="text-sm text-gray-500 flex items-center">
                          <span className="text-gray-400 mr-2">•</span>
                          {limitation}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              <div className="mt-auto">
                {tier.id === currentTier ? (
                  <div className="w-full py-2 text-center text-sm font-medium text-blue-600 bg-blue-100 rounded-lg">
                    Current Plan
                  </div>
                ) : canUpgrade(tier.id) ? (
                  <button
                    onClick={() => handleUpgrade(tier.id)}
                    disabled={loading}
                    className="w-full bg-blue-600 text-white py-2 px-4 rounded-lg font-medium hover:bg-blue-700 transition-colors disabled:opacity-50"
                  >
                    {loading ? 'Processing...' : `Upgrade to ${tier.name}`}
                  </button>
                ) : canDowngrade(tier.id) ? (
                  <button
                    onClick={() => handleUpgrade(tier.id)}
                    disabled={loading}
                    className="w-full bg-gray-600 text-white py-2 px-4 rounded-lg font-medium hover:bg-gray-700 transition-colors disabled:opacity-50"
                  >
                    {loading ? 'Processing...' : `Downgrade to ${tier.name}`}
                  </button>
                ) : (
                  <div className="w-full py-2 text-center text-sm font-medium text-gray-500 bg-gray-100 rounded-lg">
                    Contact Sales
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Billing Information */}
      <div className="bg-white rounded-lg shadow border p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Billing Information</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <h4 className="font-medium text-gray-900 mb-2">Payment Method</h4>
            <div className="text-sm text-gray-600">
              {currentTier === 'free' ? (
                <p>No payment method required for free plan</p>
              ) : (
                <div className="flex items-center space-x-2">
                  <span>💳</span>
                  <span>•••• •••• •••• 1234</span>
                  <span className="text-blue-600 cursor-pointer hover:underline">Update</span>
                </div>
              )}
            </div>
          </div>

          <div>
            <h4 className="font-medium text-gray-900 mb-2">Next Billing Date</h4>
            <div className="text-sm text-gray-600">
              {currentTier === 'free' ? (
                <p>No billing for free plan</p>
              ) : userProfile?.subscription_expires ? (
                <p>{new Date(userProfile.subscription_expires).toLocaleDateString()}</p>
              ) : (
                <p>Not available</p>
              )}
            </div>
          </div>
        </div>

        {currentTier !== 'free' && (
          <div className="mt-6 pt-6 border-t border-gray-200">
            <div className="flex justify-between items-center">
              <div>
                <h4 className="font-medium text-gray-900">Billing Management</h4>
                <p className="text-sm text-gray-600">Update payment method, view invoices, and manage subscription</p>
              </div>
              <button 
                onClick={handleManageBilling}
                disabled={loading}
                className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 transition-colors disabled:opacity-50"
              >
                {loading ? 'Opening...' : 'Manage Billing'}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Support Section */}
      <div className="bg-white rounded-lg shadow border p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Need Help?</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="text-center p-4 border border-gray-200 rounded-lg">
            <div className="text-2xl mb-2">📚</div>
            <h4 className="font-medium text-gray-900">Documentation</h4>
            <p className="text-sm text-gray-600 mt-1">Learn how to use our platform</p>
            <a href="/docs" className="text-blue-600 text-sm mt-2 inline-block hover:underline">
              View Docs
            </a>
          </div>

          <div className="text-center p-4 border border-gray-200 rounded-lg">
            <div className="text-2xl mb-2">💬</div>
            <h4 className="font-medium text-gray-900">Support</h4>
            <p className="text-sm text-gray-600 mt-1">Get help from our team</p>
            <button className="text-blue-600 text-sm mt-2 hover:underline">
              Contact Support
            </button>
          </div>

          <div className="text-center p-4 border border-gray-200 rounded-lg">
            <div className="text-2xl mb-2">📞</div>
            <h4 className="font-medium text-gray-900">Sales</h4>
            <p className="text-sm text-gray-600 mt-1">Questions about plans?</p>
            <button className="text-blue-600 text-sm mt-2 hover:underline">
              Contact Sales
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default SubscriptionManager;