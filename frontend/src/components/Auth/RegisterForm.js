import React, { useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { Link } from 'react-router-dom';

const RegisterForm = ({ onClose, onSwitchToLogin }) => {
  const { register, loading, error } = useAuth();
  const [formData, setFormData] = useState({
    username: '',
    email: '',
    first_name: '',
    last_name: '',
    password: '',
    password_confirm: ''
  });
  const [formError, setFormError] = useState('');
  const [success, setSuccess] = useState(false);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
    setFormError('');
  };

  const validateForm = () => {
    if (!formData.username || !formData.email || !formData.first_name || 
        !formData.last_name || !formData.password || !formData.password_confirm) {
      return 'Please fill in all fields';
    }

    if (formData.password !== formData.password_confirm) {
      return 'Passwords do not match';
    }

    if (formData.password.length < 8) {
      return 'Password must be at least 8 characters long';
    }

    if (!/\S+@\S+\.\S+/.test(formData.email)) {
      return 'Please enter a valid email address';
    }

    if (formData.username.length < 3) {
      return 'Username must be at least 3 characters long';
    }

    return null;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    const validationError = validateForm();
    if (validationError) {
      setFormError(validationError);
      return;
    }

    const result = await register(formData);
    
    if (result.success) {
      setSuccess(true);
    } else {
      setFormError(result.error);
    }
  };

  if (success) {
    const SuccessContent = () => (
      <div className="text-center">
        <div className="text-6xl mb-4">✅</div>
        <h2 className="text-2xl font-primary font-medium mb-4" style={{ color: 'var(--brand-fg)' }}>Registration Successful!</h2>
        <p className="font-secondary mb-6" style={{ color: 'var(--brand-fg-muted)' }}>
          We've sent a verification email to <strong>{formData.email}</strong>. 
          Please check your inbox and click the verification link to activate your account.
        </p>
        <div className="space-y-3">
          {onSwitchToLogin ? (
            <button
              onClick={onSwitchToLogin}
              className="w-full py-2 px-4 rounded-lg font-medium font-secondary transition-colors"
              style={{
                backgroundColor: 'var(--brand-accent-1)',
                color: 'white'
              }}
            >
              Sign In
            </button>
          ) : (
            <Link
              to="/login"
              className="w-full py-2 px-4 rounded-lg font-medium font-secondary transition-colors inline-block text-center"
              style={{
                backgroundColor: 'var(--brand-accent-1)',
                color: 'white'
              }}
            >
              Sign In
            </Link>
          )}
          {onClose ? (
            <button
              onClick={onClose}
              className="w-full py-2 px-4 rounded-lg font-medium font-secondary transition-colors"
              style={{
                backgroundColor: 'var(--brand-bg-elevated)',
                color: 'var(--brand-fg)',
                border: '1px solid rgba(232, 232, 232, 0.3)'
              }}
            >
              Close
            </button>
          ) : (
            <Link
              to="/"
              className="w-full py-2 px-4 rounded-lg font-medium font-secondary transition-colors inline-block text-center"
              style={{
                backgroundColor: 'var(--brand-bg-elevated)',
                color: 'var(--brand-fg)',
                border: '1px solid rgba(232, 232, 232, 0.3)'
              }}
            >
              Go to Homepage
            </Link>
          )}
        </div>
      </div>
    );

    if (onClose) {
      return (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="rounded-lg shadow-xl max-w-md w-full p-6" style={{
            backgroundColor: 'var(--brand-bg-elevated)'
          }}>
            <SuccessContent />
          </div>
        </div>
      );
    }
    
    return (
      <div className="min-h-screen flex items-center justify-center py-12 px-4 sm:px-6 lg:px-8" style={{ backgroundColor: 'var(--brand-bg)' }}>
        <div className="max-w-md w-full py-8 px-6 shadow-brand rounded-lg" style={{
          backgroundColor: 'var(--brand-bg-elevated)',
          border: '1px solid rgba(232, 232, 232, 0.1)'
        }}>
          <SuccessContent />
        </div>
      </div>
    );
  }

  const RegisterFormContent = () => (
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

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-sm font-medium font-secondary mb-1" style={{ color: 'var(--brand-fg)' }}>
              First Name *
            </label>
            <input
              type="text"
              name="first_name"
              value={formData.first_name}
              onChange={handleChange}
              className="w-full rounded px-3 py-2 focus:outline-none focus:ring-2 font-secondary"
              style={{
                border: '1px solid rgba(232, 232, 232, 0.3)',
                backgroundColor: 'var(--brand-bg-elevated)',
                color: 'var(--brand-fg)'
              }}
              placeholder="John"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium font-secondary mb-1" style={{ color: 'var(--brand-fg)' }}>
              Last Name *
            </label>
            <input
              type="text"
              name="last_name"
              value={formData.last_name}
              onChange={handleChange}
              className="w-full rounded px-3 py-2 focus:outline-none focus:ring-2 font-secondary"
              style={{
                border: '1px solid rgba(232, 232, 232, 0.3)',
                backgroundColor: 'var(--brand-bg-elevated)',
                color: 'var(--brand-fg)'
              }}
              placeholder="Doe"
              required
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium font-secondary mb-1" style={{ color: 'var(--brand-fg)' }}>
            Username *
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
              color: 'var(--brand-fg)'
            }}
            placeholder="johndoe"
            required
          />
          <p className="text-xs font-secondary mt-1" style={{ color: 'var(--brand-fg-muted)' }}>At least 3 characters, letters and numbers only</p>
        </div>

        <div>
          <label className="block text-sm font-medium font-secondary mb-1" style={{ color: 'var(--brand-fg)' }}>
            Email Address *
          </label>
          <input
            type="email"
            name="email"
            value={formData.email}
            onChange={handleChange}
            className="w-full rounded px-3 py-2 focus:outline-none focus:ring-2 font-secondary"
            style={{
              border: '1px solid rgba(232, 232, 232, 0.3)',
              backgroundColor: 'var(--brand-bg-elevated)',
              color: 'var(--brand-fg)'
            }}
            placeholder="john@example.com"
            required
          />
        </div>

        <div>
          <label className="block text-sm font-medium font-secondary mb-1" style={{ color: 'var(--brand-fg)' }}>
            Password *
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
              color: 'var(--brand-fg)'
            }}
            placeholder="Create a strong password"
            required
          />
          <p className="text-xs font-secondary mt-1" style={{ color: 'var(--brand-fg-muted)' }}>At least 8 characters with letters and numbers</p>
        </div>

        <div>
          <label className="block text-sm font-medium font-secondary mb-1" style={{ color: 'var(--brand-fg)' }}>
            Confirm Password *
          </label>
          <input
            type="password"
            name="password_confirm"
            value={formData.password_confirm}
            onChange={handleChange}
            className="w-full rounded px-3 py-2 focus:outline-none focus:ring-2 font-secondary"
            style={{
              border: '1px solid rgba(232, 232, 232, 0.3)',
              backgroundColor: 'var(--brand-bg-elevated)',
              color: 'var(--brand-fg)'
            }}
            placeholder="Confirm your password"
            required
          />
        </div>

        <div className="rounded-lg p-4" style={{
          backgroundColor: 'var(--brand-bg)',
          border: '1px solid rgba(232, 232, 232, 0.3)'
        }}>
          <h4 className="font-medium font-secondary mb-2" style={{ color: 'var(--brand-accent-1)' }}>🎉 You're getting:</h4>
          <ul className="text-sm font-secondary space-y-1" style={{ color: 'var(--brand-fg-muted)' }}>
            <li>• 100 free searches per month</li>
            <li>• Access to all public datasets</li>
            <li>• Community support</li>
            <li>• Export data in multiple formats</li>
          </ul>
        </div>

        <div className="flex items-start">
          <input
            type="checkbox"
            id="terms"
            className="mt-1 rounded"
            style={{
              borderColor: 'rgba(232, 232, 232, 0.3)',
              accentColor: 'var(--brand-accent-1)'
            }}
            required
          />
          <label htmlFor="terms" className="ml-2 text-sm font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>
            I agree to the{' '}
            <a href="/terms" className="hover:opacity-80 transition-colors" style={{ color: 'var(--brand-accent-1)' }}>Terms of Service</a>
            {' '}and{' '}
            <a href="/privacy" className="hover:opacity-80 transition-colors" style={{ color: 'var(--brand-accent-1)' }}>Privacy Policy</a>
          </label>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="w-full py-2 px-4 rounded-lg font-medium font-secondary transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          style={{
            backgroundColor: 'var(--brand-accent-1)',
            color: 'white'
          }}
        >
          {loading ? 'Creating Account...' : 'Create Account'}
        </button>
      </form>

      {onSwitchToLogin ? (
        <div className="mt-6 text-center">
          <p className="text-sm font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>
            Already have an account?{' '}
            <button
              onClick={onSwitchToLogin}
              className="font-medium font-secondary hover:opacity-80 transition-colors"
              style={{ color: 'var(--brand-accent-1)' }}
            >
              Sign in
            </button>
          </p>
        </div>
      ) : (
        <div className="mt-6 text-center">
          <p className="text-sm font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>
            Already have an account?{' '}
            <Link
              to="/login"
              className="font-medium font-secondary hover:opacity-80 transition-colors"
              style={{ color: 'var(--brand-accent-1)' }}
            >
              Sign in
            </Link>
          </p>
        </div>
      )}

      <div className="mt-6 text-center">
        <p className="text-xs font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>
          By creating an account, you agree to receive updates about new features and improvements.
          You can unsubscribe at any time.
        </p>
      </div>
    </>
  );

  // If used as modal (onClose provided), use modal styling
  if (onClose) {
    return (
      <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
        <div className="rounded-lg shadow-xl max-w-md w-full p-6 max-h-[90vh] overflow-y-auto" style={{
          backgroundColor: 'var(--brand-bg-elevated)'
        }}>
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-2xl font-primary font-medium" style={{ color: 'var(--brand-fg)' }}>Create Account</h2>
            <button
              onClick={onClose}
              className="hover:opacity-80 transition-colors"
              style={{ color: 'var(--brand-fg-muted)' }}
            >
              <span className="text-2xl">×</span>
            </button>
          </div>
          <RegisterFormContent />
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
                <linearGradient id="registerLogoGradient" x1="0%" y1="0%" x2="100%" y2="100%">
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
                fill="url(#registerLogoGradient)"
              >
                W
              </text>
            </svg>
          </div>
          <h2 className="mt-6 text-center text-3xl font-primary font-medium" style={{ color: 'var(--brand-fg)' }}>
            Create your account
          </h2>
          <p className="mt-2 text-center text-sm font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>
            Or{' '}
            <Link
              to="/login"
              className="font-medium font-secondary hover:opacity-80 transition-colors"
              style={{ color: 'var(--brand-accent-1)' }}
            >
              sign in to your existing account
            </Link>
          </p>
        </div>
        <div className="py-8 px-6 shadow-brand rounded-lg max-h-[80vh] overflow-y-auto" style={{
          backgroundColor: 'var(--brand-bg-elevated)',
          border: '1px solid rgba(232, 232, 232, 0.1)'
        }}>
          <RegisterFormContent />
        </div>
      </div>
    </div>
  );
};

export default RegisterForm;
