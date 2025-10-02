import React from 'react';
import { useAuth } from './contexts/AuthContext';

const PremiumUpgradeModal = ({ isOpen, onClose, feature = 'stealth mode' }) => {
  const { user, subscriptionTier } = useAuth();

  if (!isOpen) return null;

  const plans = [
    {
      name: 'Pro',
      price: '$9.99',
      period: 'month',
      features: [
        'Unlimited dataset searches',
        'Advanced filtering options',
        'Stealth mode theme access',
        'Priority support',
        'Export to multiple formats',
        'API access (10,000 calls/month)',
      ],
      popular: true,
      cta: 'Upgrade to Pro',
    },
    {
      name: 'Enterprise',
      price: '$29.99',
      period: 'month',
      features: [
        'Everything in Pro',
        'Advanced API access (100,000 calls/month)',
        'Custom data sources',
        'White-label options',
        'Dedicated support',
        'Custom integrations',
      ],
      popular: false,
      cta: 'Go Enterprise',
    },
  ];

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 z-50 overflow-y-auto">
      <div className="flex min-h-full items-start sm:items-center justify-center p-4 sm:p-6">
        <div className="bg-white dark:bg-slate-800 stealth:bg-black rounded-lg shadow-xl max-w-4xl w-full max-h-[calc(100vh-2rem)] sm:max-h-[90vh] overflow-y-auto my-4 sm:my-0">
          {/* Header */}
          <div className="flex items-center justify-between p-6 border-b border-slate-200 dark:border-slate-700 stealth:border-slate-800">
            <div>
              <h2 className="text-2xl font-bold text-slate-900 dark:text-slate-100 stealth:text-slate-200">
                Unlock {feature}
              </h2>
              <p className="text-slate-600 dark:text-slate-400 stealth:text-slate-400 mt-1">
                Upgrade to premium for exclusive features and enhanced experience
              </p>
            </div>
            <button
              onClick={onClose}
              className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-300 stealth:hover:text-slate-300"
            >
              <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>

          {/* Feature Highlight */}
          <div className="p-6 bg-gradient-to-r from-slate-50 to-blue-50 dark:from-slate-900 dark:to-blue-900/20 stealth:from-black stealth:to-slate-900/50">
            <div className="flex items-center space-x-4">
              <div className="w-16 h-16 bg-slate-900 dark:bg-black stealth:bg-slate-800 rounded-lg flex items-center justify-center">
                <span className="text-2xl">🥷</span>
              </div>
              <div>
                <h3 className="text-lg font-semibold text-slate-900 dark:text-slate-100 stealth:text-slate-200">
                  Stealth Mode
                </h3>
                <p className="text-slate-600 dark:text-slate-400 stealth:text-slate-400">
                  Ultra-dark interface with black map tiles for the ultimate night-time experience
                </p>
              </div>
            </div>
          </div>

          {/* Pricing Plans */}
          <div className="p-6">
            <div className="grid md:grid-cols-2 gap-6">
              {plans.map((plan, index) => (
                <div
                  key={plan.name}
                  className={`
                    relative rounded-lg p-6 border-2 transition-all duration-200
                    ${plan.popular 
                      ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20 stealth:bg-blue-950/30' 
                      : 'border-slate-200 dark:border-slate-700 stealth:border-slate-800 bg-white dark:bg-slate-800 stealth:bg-slate-900'
                    }
                  `}
                >
                  {plan.popular && (
                    <div className="absolute -top-3 left-1/2 transform -translate-x-1/2">
                      <span className="bg-blue-600 text-white px-4 py-1 rounded-full text-sm font-medium">
                        Most Popular
                      </span>
                    </div>
                  )}

                  <div className="text-center mb-6">
                    <h3 className="text-xl font-bold text-slate-900 dark:text-slate-100 stealth:text-slate-200">
                      {plan.name}
                    </h3>
                    <div className="mt-2">
                      <span className="text-3xl font-bold text-slate-900 dark:text-slate-100 stealth:text-slate-200">
                        {plan.price}
                      </span>
                      <span className="text-slate-500 dark:text-slate-400 stealth:text-slate-400">
                        /{plan.period}
                      </span>
                    </div>
                  </div>

                  <ul className="space-y-3 mb-8">
                    {plan.features.map((feature, featureIndex) => (
                      <li key={featureIndex} className="flex items-start">
                        <svg className="w-5 h-5 text-green-500 mt-0.5 mr-3 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                        </svg>
                        <span className="text-slate-700 dark:text-slate-300 stealth:text-slate-300 text-sm">
                          {feature}
                        </span>
                      </li>
                    ))}
                  </ul>

                  <button
                    onClick={() => {
                      // TODO: Implement subscription flow
                      console.log(`Upgrading to ${plan.name}`);
                      alert(`Subscription flow for ${plan.name} would be implemented here`);
                    }}
                    className={`
                      w-full py-3 px-4 rounded-lg font-medium transition-colors
                      ${plan.popular
                        ? 'bg-blue-600 hover:bg-blue-700 text-white'
                        : 'bg-slate-200 hover:bg-slate-300 dark:bg-slate-700 dark:hover:bg-slate-600 stealth:bg-slate-800 stealth:hover:bg-slate-700 text-slate-800 dark:text-slate-200 stealth:text-slate-200'
                      }
                    `}
                  >
                    {plan.cta}
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* Current Plan Info */}
          {user && (
            <div className="p-6 bg-slate-50 dark:bg-slate-900 stealth:bg-slate-950 border-t border-slate-200 dark:border-slate-700 stealth:border-slate-800">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-slate-600 dark:text-slate-400 stealth:text-slate-400">
                    Current Plan
                  </p>
                  <p className="font-medium text-slate-900 dark:text-slate-100 stealth:text-slate-200 capitalize">
                    {subscriptionTier} Tier
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-sm text-slate-600 dark:text-slate-400 stealth:text-slate-400">
                    Signed in as
                  </p>
                  <p className="font-medium text-slate-900 dark:text-slate-100 stealth:text-slate-200">
                    {user.username}
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Footer */}
          <div className="p-6 text-center border-t border-slate-200 dark:border-slate-700 stealth:border-slate-800">
            <p className="text-sm text-slate-600 dark:text-slate-400 stealth:text-slate-400">
              30-day money-back guarantee • Cancel anytime • No hidden fees
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PremiumUpgradeModal;