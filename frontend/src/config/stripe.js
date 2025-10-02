import { loadStripe } from '@stripe/stripe-js';

// Load Stripe publishable key from environment variables
const stripePublishableKey = process.env.REACT_APP_STRIPE_PUBLISHABLE_KEY || 'pk_test_51OqF7JBz5v0L3X4H3nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4nF4';

// Initialize Stripe
export const stripePromise = loadStripe(stripePublishableKey);

// Stripe configuration
export const stripeConfig = {
  appearance: {
    theme: 'stripe',
    variables: {
      colorPrimary: '#3b82f6',
      colorBackground: '#ffffff',
      colorText: '#1f2937',
      colorDanger: '#ef4444',
      fontFamily: 'Inter, system-ui, sans-serif',
      spacingUnit: '4px',
      borderRadius: '8px'
    }
  },
  locale: 'en'
};