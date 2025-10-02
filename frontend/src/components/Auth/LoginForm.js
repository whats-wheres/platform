import React, { useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { Link, useNavigate, useLocation } from 'react-router-dom';

const LoginForm = ({ onClose, onSwitchToRegister }) => {
  const { login, loading, error } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [formData, setFormData] = useState({
    username: '',
    password: ''
  });
  const [formError, setFormError] = useState('');

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
    setFormError('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!formData.username || !formData.password) {
      setFormError('Please fill in all fields');
      return;
    }

    const result = await login(formData.username, formData.password);
    
    if (result.success) {
      if (onClose) {
        onClose();
      } else {
        // Redirect to intended page or dashboard
        const from = location.state?.from?.pathname || '/dashboard';
        navigate(from, { replace: true });
      }
    } else {
      setFormError(result.error);
    }
  };

  // If used as modal (onClose provided), use modal styling
  if (onClose) {
    return (
      <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
        <div className="bg-white rounded-lg shadow-xl max-w-md w-full p-6">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-2xl font-bold text-gray-900">Sign In</h2>
            <button
              onClick={onClose}
              className="text-gray-400 hover:text-gray-600 transition-colors"
            >
              <span className="text-2xl">×</span>
            </button>
          </div>
          <LoginFormContent 
            formData={formData}
            handleChange={handleChange}
            handleSubmit={handleSubmit}
            formError={formError}
            error={error}
            loading={loading}
            onSwitchToRegister={onSwitchToRegister}
          />
        </div>
      </div>
    );
  }

  // If used as page component, use full page styling
  return (
    <div className="min-h-screen flex items-center justify-center py-12 px-4 sm:px-6 lg:px-8" style={{ backgroundColor: 'var(--brand-bg)' }}>
      <div className="max-w-md w-full space-y-8">
        <div>
          <div className="mx-auto h-12 w-12 flex items-center justify-center">
            <svg width="48" height="48" viewBox="0 0 100 100">
              <defs>
                <linearGradient id="loginLogoGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stopColor="#b88af4" />
                  <stop offset="50%" stopColor="#9bb1d6" />
                  <stop offset="100%" stopColor="#6bff25" />
                </linearGradient>
              </defs>
              <text 
                x="50" 
                y="70" 
                fontSize="60" 
                fontFamily="Raleway, sans-serif" 
                fontWeight="500"
                textAnchor="middle" 
                fill="url(#loginLogoGradient)"
              >
                W
              </text>
            </svg>
          </div>
          <h2 className="mt-6 text-center text-3xl font-primary font-medium" style={{ color: 'var(--brand-fg)' }}>
            Sign in to your account
          </h2>
          <p className="mt-2 text-center text-sm font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>
            Or{' '}
            <Link
              to="/register"
              className="font-medium hover:opacity-80 transition-colors"
              style={{ color: 'var(--brand-accent-1)' }}
            >
              create a new account
            </Link>
          </p>
        </div>
        <div className="py-8 px-6 shadow-brand rounded-lg" style={{ 
          backgroundColor: 'var(--brand-bg-elevated)', 
          border: '1px solid rgba(232, 232, 232, 0.1)' 
        }}>
          <LoginFormContent 
            formData={formData}
            handleChange={handleChange}
            handleSubmit={handleSubmit}
            formError={formError}
            error={error}
            loading={loading}
          />
        </div>
      </div>
    </div>
  );
};

// Shared form content component
const LoginFormContent = ({ 
  formData, 
  handleChange, 
  handleSubmit, 
  formError, 
  error, 
  loading,
  onSwitchToRegister 
}) => {
  return (
    <>
      <form onSubmit={handleSubmit} className="space-y-4">
        {(formError || error) && (
          <div className="px-4 py-3 rounded" style={{
            backgroundColor: 'rgba(239, 68, 68, 0.1)',
            border: '1px solid rgba(239, 68, 68, 0.3)',
            color: 'var(--brand-fg)'
          }}>
            {formError || error}
          </div>
        )}

        <div>
          <label className="block text-sm font-medium font-secondary mb-1" style={{ color: 'var(--brand-fg)' }}>
            Username or Email
          </label>
          <input
            type="text"
            name="username"
            value={formData.username}
            onChange={handleChange}
            className="w-full rounded px-3 py-2 focus:outline-none focus:ring-2 font-secondary"
            style={{
              border: '1px solid rgba(232, 232, 232, 0.3)',
              backgroundColor: 'var(--brand-bg-elevated)',
              color: 'var(--brand-fg)',
              focusRingColor: 'var(--brand-accent-1)'
            }}
            placeholder="Enter your username or email"
            required
          />
        </div>

        <div>
          <label className="block text-sm font-medium font-secondary mb-1" style={{ color: 'var(--brand-fg)' }}>
            Password
          </label>
          <input
            type="password"
            name="password"
            value={formData.password}
            onChange={handleChange}
            className="w-full rounded px-3 py-2 focus:outline-none focus:ring-2 font-secondary"
            style={{
              border: '1px solid rgba(232, 232, 232, 0.3)',
              backgroundColor: 'var(--brand-bg-elevated)',
              color: 'var(--brand-fg)',
              focusRingColor: 'var(--brand-accent-1)'
            }}
            placeholder="Enter your password"
            required
          />
        </div>

        <div className="flex items-center justify-between">
          <label className="flex items-center">
            <input type="checkbox" className="rounded" style={{
              borderColor: 'rgba(232, 232, 232, 0.3)',
              accentColor: 'var(--brand-accent-1)'
            }} />
            <span className="ml-2 text-sm font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>Remember me</span>
          </label>
          <button
            type="button"
            className="text-sm font-secondary hover:opacity-80 transition-colors"
            style={{ color: 'var(--brand-accent-1)' }}
          >
            Forgot password?
          </button>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="w-full py-2 px-4 rounded-lg font-medium font-secondary transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          style={{
            backgroundColor: 'var(--brand-accent-1)',
            color: 'white',
            ':hover': {
              backgroundColor: 'var(--brand-accent-2)'
            }
          }}
        >
          {loading ? 'Signing In...' : 'Sign In'}
        </button>
      </form>

      {onSwitchToRegister && (
        <div className="mt-6 text-center">
          <p className="text-sm font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>
            Don't have an account?{' '}
            <button
              onClick={onSwitchToRegister}
              className="font-medium font-secondary hover:opacity-80 transition-colors"
              style={{ color: 'var(--brand-accent-1)' }}
            >
              Sign up
            </button>
          </p>
        </div>
      )}

      <div className="mt-6">
        <div className="relative">
          <div className="absolute inset-0 flex items-center">
            <div className="w-full border-t" style={{ borderColor: 'rgba(232, 232, 232, 0.3)' }} />
          </div>
          <div className="relative flex justify-center text-sm">
            <span className="px-2 font-secondary" style={{
              backgroundColor: 'var(--brand-bg-elevated)',
              color: 'var(--brand-fg-muted)'
            }}>Or continue with</span>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3">
          <button className="w-full inline-flex justify-center py-2 px-4 rounded-md shadow-sm text-sm font-medium font-secondary transition-colors" style={{
            border: '1px solid rgba(232, 232, 232, 0.3)',
            backgroundColor: 'var(--brand-bg)',
            color: 'var(--brand-fg-muted)',
            ':hover': {
              backgroundColor: 'var(--brand-bg-elevated)'
            }
          }}>
            <span className="mr-2">🔗</span>
            API Key
          </button>
          <button className="w-full inline-flex justify-center py-2 px-4 rounded-md shadow-sm text-sm font-medium font-secondary transition-colors" style={{
            border: '1px solid rgba(232, 232, 232, 0.3)',
            backgroundColor: 'var(--brand-bg)',
            color: 'var(--brand-fg-muted)',
            ':hover': {
              backgroundColor: 'var(--brand-bg-elevated)'
            }
          }}>
            <span className="mr-2">🎫</span>
            SSO
          </button>
        </div>
      </div>
    </>
  );
};

export default LoginForm;