import React, { useEffect, useState } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import billingService from '../services/billingService';

const PaymentCallback = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [status, setStatus] = useState('processing');
  const [message, setMessage] = useState('Processing payment...');

  useEffect(() => {
    const handlePaymentResult = async () => {
      const paymentStatus = searchParams.get('payment');
      const tier = searchParams.get('tier');

      if (paymentStatus === 'success') {
        try {
          // Wait a moment for webhooks to process
          setTimeout(async () => {
            try {
              // Refresh subscription status
              await billingService.getSubscriptionStatus();
              setStatus('success');
              setMessage(`Successfully subscribed to ${tier || 'new'} plan! Redirecting...`);
              
              // Redirect to dashboard after 3 seconds
              setTimeout(() => {
                navigate('/dashboard');
              }, 3000);
            } catch (error) {
              setStatus('success');
              setMessage('Payment successful! It may take a few moments for your subscription to activate.');
              setTimeout(() => {
                navigate('/dashboard');
              }, 3000);
            }
          }, 2000);
        } catch (error) {
          setStatus('error');
          setMessage('Payment was successful, but there was an issue updating your account. Please contact support if you don\'t see your subscription updated shortly.');
        }
      } else if (paymentStatus === 'cancelled') {
        setStatus('cancelled');
        setMessage('Payment was cancelled. You can try again anytime.');
        setTimeout(() => {
          navigate('/dashboard');
        }, 3000);
      } else {
        // No payment status, redirect to dashboard
        navigate('/dashboard');
      }
    };

    handlePaymentResult();
  }, [searchParams, navigate]);

  const getIcon = () => {
    switch (status) {
      case 'success':
        return '✅';
      case 'error':
        return '❌';
      case 'cancelled':
        return '⚠️';
      default:
        return '⏳';
    }
  };

  const getBackgroundColor = () => {
    switch (status) {
      case 'success':
        return 'bg-green-50 border-green-200';
      case 'error':
        return 'bg-red-50 border-red-200';
      case 'cancelled':
        return 'bg-yellow-50 border-yellow-200';
      default:
        return 'bg-blue-50 border-blue-200';
    }
  };

  const getTextColor = () => {
    switch (status) {
      case 'success':
        return 'text-green-800';
      case 'error':
        return 'text-red-800';
      case 'cancelled':
        return 'text-yellow-800';
      default:
        return 'text-blue-800';
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
      <div className="max-w-md w-full">
        <div className={`border rounded-lg p-8 text-center ${getBackgroundColor()}`}>
          <div className="text-6xl mb-4">{getIcon()}</div>
          <h1 className={`text-2xl font-bold mb-4 ${getTextColor()}`}>
            {status === 'success' && 'Payment Successful!'}
            {status === 'error' && 'Something Went Wrong'}
            {status === 'cancelled' && 'Payment Cancelled'}
            {status === 'processing' && 'Processing Payment...'}
          </h1>
          <p className={`text-lg mb-6 ${getTextColor()}`}>
            {message}
          </p>
          
          {status !== 'processing' && (
            <div className="space-y-3">
              <button
                onClick={() => navigate('/dashboard')}
                className="w-full bg-blue-600 text-white py-2 px-4 rounded-lg font-medium hover:bg-blue-700 transition-colors"
              >
                Go to Dashboard
              </button>
              
              {status === 'cancelled' && (
                <button
                  onClick={() => navigate('/pricing')}
                  className="w-full bg-gray-600 text-white py-2 px-4 rounded-lg font-medium hover:bg-gray-700 transition-colors"
                >
                  View Pricing Again
                </button>
              )}
            </div>
          )}
        </div>
        
        {status === 'processing' && (
          <div className="mt-4 text-center">
            <div className="inline-flex items-center px-4 py-2 bg-white rounded-lg shadow">
              <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-600 mr-2"></div>
              <span className="text-sm text-gray-600">Please wait...</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default PaymentCallback;