import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000/api';

class BillingService {
  constructor() {
    this.apiClient = axios.create({
      baseURL: `${API_BASE_URL}/billing`,
      headers: {
        'Content-Type': 'application/json',
      }
    });

    // Add auth interceptor
    this.apiClient.interceptors.request.use(
      (config) => {
        const token = localStorage.getItem('authToken');
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => {
        return Promise.reject(error);
      }
    );
  }

  // Get available products and pricing
  async getProducts() {
    try {
      const response = await this.apiClient.get('/products/');
      return response.data;
    } catch (error) {
      console.error('Error fetching products:', error);
      throw error;
    }
  }

  // Create Stripe Checkout session
  async createCheckoutSession(priceId, options = {}) {
    try {
      const response = await this.apiClient.post('/checkout/create-session/', {
        price_id: priceId,
        success_url: options.successUrl || `${window.location.origin}/dashboard?payment=success`,
        cancel_url: options.cancelUrl || `${window.location.origin}/dashboard?payment=cancelled`,
        trial_days: options.trialDays
      });
      return response.data;
    } catch (error) {
      console.error('Error creating checkout session:', error);
      throw error;
    }
  }

  // Create customer portal session
  async createPortalSession(returnUrl = null) {
    try {
      const response = await this.apiClient.post('/portal/create-session/', {
        return_url: returnUrl || `${window.location.origin}/dashboard`
      });
      return response.data;
    } catch (error) {
      console.error('Error creating portal session:', error);
      throw error;
    }
  }

  // Get subscription status
  async getSubscriptionStatus() {
    try {
      const response = await this.apiClient.get('/subscription/status/');
      return response.data;
    } catch (error) {
      console.error('Error fetching subscription status:', error);
      throw error;
    }
  }

  // Cancel subscription
  async cancelSubscription(atPeriodEnd = true) {
    try {
      const response = await this.apiClient.post('/subscription/cancel/', {
        at_period_end: atPeriodEnd
      });
      return response.data;
    } catch (error) {
      console.error('Error cancelling subscription:', error);
      throw error;
    }
  }

  // Sync payment methods
  async syncPaymentMethods() {
    try {
      const response = await this.apiClient.post('/payment-methods/sync/');
      return response.data;
    } catch (error) {
      console.error('Error syncing payment methods:', error);
      throw error;
    }
  }
}

export default new BillingService();