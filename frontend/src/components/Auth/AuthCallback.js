import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { supabase } from '../../lib/supabase';

const AuthCallback = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [status, setStatus] = useState('processing'); // processing, success, error
  const [message, setMessage] = useState('Processing authentication...');

  useEffect(() => {
    const handleAuthCallback = async () => {
      try {
        // Get the URL hash parameters
        const hashParams = new URLSearchParams(window.location.hash.substring(1));
        const accessToken = hashParams.get('access_token');
        const refreshToken = hashParams.get('refresh_token');
        const type = hashParams.get('type');
        const error = hashParams.get('error');
        const errorDescription = hashParams.get('error_description');

        // Check for errors first
        if (error) {
          setStatus('error');
          setMessage(errorDescription || 'Authentication failed');

          // Redirect to login after showing error
          setTimeout(() => {
            navigate('/login?error=' + encodeURIComponent(error));
          }, 3000);
          return;
        }

        // Handle different authentication types
        switch (type) {
          case 'signup':
            await handleSignupConfirmation();
            break;

          case 'recovery':
            await handlePasswordReset();
            break;

          case 'email_change':
            await handleEmailChange();
            break;

          default:
            // Generic token handling
            if (accessToken && refreshToken) {
              await handleTokenExchange(accessToken, refreshToken);
            } else {
              // Just check the current session
              await handleSessionCheck();
            }
        }
      } catch (error) {
        console.error('Auth callback error:', error);
        setStatus('error');
        setMessage('Authentication callback failed: ' + error.message);

        setTimeout(() => {
          navigate('/login?error=callback_failed');
        }, 3000);
      }
    };

    const handleSignupConfirmation = async () => {
      setMessage('Confirming your email address...');

      // The session should be automatically established by Supabase
      const { data: { session }, error } = await supabase.auth.getSession();

      if (error) {
        throw error;
      }

      if (session) {
        setStatus('success');
        setMessage('Email confirmed successfully! Redirecting to dashboard...');

        // Redirect to dashboard
        setTimeout(() => {
          navigate('/dashboard');
        }, 2000);
      } else {
        throw new Error('No session found after email confirmation');
      }
    };

    const handlePasswordReset = async () => {
      setMessage('Password reset confirmed. You can now set a new password.');
      setStatus('success');

      // Redirect to password reset form
      setTimeout(() => {
        navigate('/reset-password/confirm');
      }, 2000);
    };

    const handleEmailChange = async () => {
      setMessage('Email change confirmed!');
      setStatus('success');

      // Redirect to profile or dashboard
      setTimeout(() => {
        navigate('/profile');
      }, 2000);
    };

    const handleTokenExchange = async (accessToken, refreshToken) => {
      setMessage('Establishing your session...');

      // Set the session using the tokens
      const { data: { session }, error } = await supabase.auth.setSession({
        access_token: accessToken,
        refresh_token: refreshToken
      });

      if (error) {
        throw error;
      }

      if (session) {
        setStatus('success');
        setMessage('Authentication successful! Redirecting...');

        setTimeout(() => {
          navigate('/dashboard');
        }, 2000);
      }
    };

    const handleSessionCheck = async () => {
      setMessage('Checking your authentication status...');

      const { data: { session }, error } = await supabase.auth.getSession();

      if (error) {
        throw error;
      }

      if (session) {
        setStatus('success');
        setMessage('You are already authenticated. Redirecting...');

        setTimeout(() => {
          navigate('/dashboard');
        }, 1000);
      } else {
        setStatus('error');
        setMessage('No active session found.');

        setTimeout(() => {
          navigate('/login');
        }, 2000);
      }
    };

    handleAuthCallback();
  }, [navigate]);

  return (
    <div className="min-h-screen flex items-centre justify-centre bg-gray-50">
      <div className="max-w-md w-full space-y-8 p-8">
        <div className="text-centre">
          <div className="mx-auto h-12 w-12 flex items-centre justify-centre">
            {status === 'processing' && (
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
            )}
            {status === 'success' && (
              <svg
                className="h-8 w-8 text-green-600"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="2"
                  d="M5 13l4 4L19 7"
                />
              </svg>
            )}
            {status === 'error' && (
              <svg
                className="h-8 w-8 text-red-600"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="2"
                  d="M6 18L18 6M6 6l12 12"
                />
              </svg>
            )}
          </div>

          <h2 className="mt-4 text-2xl font-bold text-gray-900">
            {status === 'processing' && 'Processing...'}
            {status === 'success' && 'Success!'}
            {status === 'error' && 'Authentication Error'}
          </h2>

          <p className="mt-2 text-gray-600">
            {message}
          </p>
        </div>
      </div>
    </div>
  );
};

export default AuthCallback;