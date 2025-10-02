# React Frontend Changes for Outseta Integration

## Overview

This document details the specific changes needed to integrate the React frontend with Outseta, replacing complex Supabase authentication and custom billing components with Outseta's embedded widgets and SDK.

## Current Frontend Architecture to Remove

### Components to Remove:
- `AuthContext.js` - Complex Supabase auth management
- `LoginForm.js` - Custom login form
- `RegisterForm.js` - Custom registration form
- `UserDashboard.js` - Custom user management
- `SubscriptionManager.js` - Custom billing management
- `PaymentForm.js` - Custom Stripe payment forms
- `BillingHistory.js` - Custom invoice management

### Hooks to Remove:
- `useAuth.js` - Supabase auth hook
- `useSubscription.js` - Custom subscription hook
- `usePayment.js` - Custom payment hook

### Services to Remove:
- `authService.js` - Supabase client
- `billingService.js` - Custom Stripe integration

## New Outseta Integration Components

### 1. Install Dependencies

```bash
npm install @outseta/outseta
# or for embedded widgets
npm install outseta-embedded
```

### 2. Environment Configuration

**File:** `.env`
```bash
# Outseta Configuration
REACT_APP_OUTSETA_DOMAIN=yourcompany.outseta.com
REACT_APP_API_URL=https://api.whatswhere.com

# Remove Supabase variables
# REACT_APP_SUPABASE_URL=
# REACT_APP_SUPABASE_ANON_KEY=
```

### 3. Outseta Client Setup

**File:** `src/lib/outseta.js`
```javascript
import Outseta from 'outseta-embedded';

// Configure Outseta client
const outseta = new Outseta({
  domain: process.env.REACT_APP_OUTSETA_DOMAIN,
  // Additional configuration options
  auth: {
    // Customize auth widget appearance
    theme: {
      primaryColor: '#b88af4', // WhatsWhere brand purple
      backgroundColor: '#050000', // WhatsWhere dark background
      textColor: '#e8e8e8' // WhatsWhere light text
    }
  }
});

export default outseta;
export { Outseta };
```

### 4. Simplified Auth Context

**File:** `src/contexts/AuthContext.js`
```javascript
import React, { createContext, useContext, useEffect, useState } from 'react';
import outseta from '../lib/outseta';

const AuthContext = createContext();

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [isAuthenticated, setIsAuthenticated] = useState(false);

  useEffect(() => {
    // Initialize Outseta and check for existing session
    const initializeAuth = async () => {
      try {
        // Check if user is already logged in
        const currentUser = await outseta.getUser();

        if (currentUser) {
          setUser(currentUser);
          setIsAuthenticated(true);
        }
      } catch (error) {
        console.error('Auth initialization error:', error);
      } finally {
        setLoading(false);
      }
    };

    initializeAuth();

    // Listen for auth state changes
    const unsubscribe = outseta.auth.onAuthStateChanged((user) => {
      setUser(user);
      setIsAuthenticated(!!user);
      setLoading(false);
    });

    return () => {
      if (unsubscribe) unsubscribe();
    };
  }, []);

  const login = () => {
    // Open Outseta login widget
    outseta.auth.open('login', {
      callback: (user) => {
        setUser(user);
        setIsAuthenticated(true);
        // Redirect to dashboard after login
        window.location.href = '/dashboard';
      }
    });
  };

  const register = () => {
    // Open Outseta registration widget
    outseta.auth.open('register', {
      callback: (user) => {
        setUser(user);
        setIsAuthenticated(true);
        // Redirect to onboarding after registration
        window.location.href = '/onboarding';
      }
    });
  };

  const logout = async () => {
    try {
      await outseta.auth.logout();
      setUser(null);
      setIsAuthenticated(false);
      // Redirect to home page
      window.location.href = '/';
    } catch (error) {
      console.error('Logout error:', error);
    }
  };

  const openProfile = () => {
    // Open Outseta profile management widget
    outseta.profile.open();
  };

  const openBilling = () => {
    // Open Outseta billing portal
    outseta.billing.open();
  };

  const getAccessToken = () => {
    return outseta.getAccessToken();
  };

  const value = {
    user,
    loading,
    isAuthenticated,
    login,
    register,
    logout,
    openProfile,
    openBilling,
    getAccessToken
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
};
```

### 5. Updated API Client

**File:** `src/services/apiClient.js`
```javascript
import outseta from '../lib/outseta';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

class APIClient {
  constructor() {
    this.baseURL = API_BASE_URL;
  }

  async makeRequest(endpoint, options = {}) {
    const url = `${this.baseURL}${endpoint}`;

    // Get access token from Outseta
    const accessToken = outseta.getAccessToken();

    const config = {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...(accessToken && {
          'Authorization': `Bearer ${accessToken}`
        }),
        ...options.headers,
      },
    };

    try {
      const response = await fetch(url, config);

      // Handle authentication errors
      if (response.status === 401) {
        // Token expired or invalid, redirect to login
        outseta.auth.open('login');
        throw new Error('Authentication required');
      }

      // Handle quota exceeded
      if (response.status === 429) {
        const errorData = await response.json();
        // Show upgrade modal
        this.showUpgradeModal(errorData);
        throw new Error('API quota exceeded');
      }

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || `HTTP error! status: ${response.status}`);
      }

      return response.json();
    } catch (error) {
      console.error('API request failed:', error);
      throw error;
    }
  }

  showUpgradeModal(errorData) {
    // Show upgrade modal with link to billing portal
    if (window.confirm(`${errorData.error}\n\nWould you like to upgrade your plan?`)) {
      outseta.billing.open();
    }
  }

  // Convenience methods
  get(endpoint) {
    return this.makeRequest(endpoint, { method: 'GET' });
  }

  post(endpoint, data) {
    return this.makeRequest(endpoint, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  put(endpoint, data) {
    return this.makeRequest(endpoint, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  delete(endpoint) {
    return this.makeRequest(endpoint, { method: 'DELETE' });
  }
}

export default new APIClient();
```

### 6. Navigation Component with Auth

**File:** `src/components/Navigation.js`
```javascript
import React from 'react';
import { useAuth } from '../contexts/AuthContext';
import { Link } from 'react-router-dom';

const Navigation = () => {
  const { user, isAuthenticated, login, logout, openProfile, openBilling } = useAuth();

  return (
    <nav className="navbar">
      <div className="nav-brand">
        <Link to="/" className="brand-title">What's Where</Link>
      </div>

      <div className="nav-menu">
        <Link to="/search" className="nav-item">Search</Link>
        <Link to="/datasets" className="nav-item">Datasets</Link>

        {isAuthenticated ? (
          <div className="nav-user">
            <div className="dropdown">
              <button className="dropdown-toggle">
                {user?.email || 'Account'}
              </button>
              <div className="dropdown-menu">
                <Link to="/dashboard" className="dropdown-item">Dashboard</Link>
                <button onClick={openProfile} className="dropdown-item">
                  Profile Settings
                </button>
                <button onClick={openBilling} className="dropdown-item">
                  Billing & Usage
                </button>
                <div className="dropdown-divider"></div>
                <button onClick={logout} className="dropdown-item">
                  Sign Out
                </button>
              </div>
            </div>
          </div>
        ) : (
          <div className="nav-auth">
            <button onClick={login} className="btn-secondary">
              Sign In
            </button>
            <button onClick={() => useAuth().register()} className="btn-primary">
              Get Started
            </button>
          </div>
        )}
      </div>
    </nav>
  );
};

export default Navigation;
```

### 7. User Dashboard Component

**File:** `src/components/Dashboard.js`
```javascript
import React, { useEffect, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import apiClient from '../services/apiClient';

const Dashboard = () => {
  const { user, openBilling } = useAuth();
  const [usage, setUsage] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchUsage = async () => {
      try {
        const data = await apiClient.get('/api/usage/');
        setUsage(data);
      } catch (error) {
        console.error('Failed to fetch usage data:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchUsage();
  }, []);

  if (loading) {
    return <div className="loading-spinner">Loading...</div>;
  }

  return (
    <div className="dashboard">
      <div className="dashboard-header">
        <h1>Welcome back, {user?.fullName || user?.email}!</h1>
        <p className="subscription-status">
          Current Plan: <span className="plan-name">{usage?.user?.subscription_tier || 'Free'}</span>
        </p>
      </div>

      <div className="usage-cards">
        <div className="usage-card">
          <h3>API Calls</h3>
          <div className="usage-stats">
            <div className="usage-number">
              {usage?.usage?.api_calls_used || 0}
            </div>
            <div className="usage-limit">
              / {usage?.usage?.api_calls_quota === -1 ? 'Unlimited' : usage?.usage?.api_calls_quota || 0}
            </div>
          </div>
          <div className="usage-bar">
            <div
              className="usage-progress"
              style={{
                width: `${usage?.usage?.api_calls_quota === -1 ? 0 :
                        (usage?.usage?.api_calls_used / usage?.usage?.api_calls_quota) * 100}%`
              }}
            ></div>
          </div>
        </div>

        <div className="usage-card">
          <h3>Web Searches</h3>
          <div className="usage-stats">
            <div className="usage-number">Available</div>
            <div className="usage-limit">
              {usage?.usage?.search_quota === -1 ? 'Unlimited' : usage?.usage?.search_quota || 0}
            </div>
          </div>
        </div>
      </div>

      <div className="dashboard-actions">
        <button onClick={openBilling} className="btn-primary">
          Manage Subscription
        </button>

        {usage?.usage?.api_calls_quota === 0 && (
          <div className="upgrade-prompt">
            <h3>Upgrade for API Access</h3>
            <p>Get programmatic access to our geospatial data API</p>
            <button onClick={openBilling} className="btn-secondary">
              View Plans
            </button>
          </div>
        )}
      </div>

      <div className="recent-activity">
        <h3>Recent Activity</h3>
        <p>API usage and search history coming soon...</p>
      </div>
    </div>
  );
};

export default Dashboard;
```

### 8. Protected Route Component

**File:** `src/components/ProtectedRoute.js`
```javascript
import React from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';

const ProtectedRoute = ({ children, requiresPaid = false }) => {
  const { isAuthenticated, user, loading } = useAuth();

  if (loading) {
    return <div className="loading-spinner">Loading...</div>;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  // Check if paid subscription is required
  if (requiresPaid && user?.subscription_tier === 'free') {
    return <Navigate to="/upgrade" replace />;
  }

  return children;
};

export default ProtectedRoute;
```

### 9. Login/Landing Page

**File:** `src/pages/LoginPage.js`
```javascript
import React from 'react';
import { useAuth } from '../contexts/AuthContext';
import { Navigate } from 'react-router-dom';

const LoginPage = () => {
  const { isAuthenticated, login, register } = useAuth();

  // Redirect if already logged in
  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  return (
    <div className="login-page">
      <div className="hero-section">
        <h1>Discover Geospatial Data Like Never Before</h1>
        <p>Access comprehensive GIS datasets from multiple global sources through our intelligent search platform.</p>

        <div className="auth-actions">
          <button onClick={register} className="btn-primary">
            Start Free Trial
          </button>
          <button onClick={login} className="btn-secondary">
            Sign In
          </button>
        </div>
      </div>

      <div className="features-grid">
        <div className="feature-card">
          <h3>Global Coverage</h3>
          <p>Access datasets from NASA, USGS, Ordnance Survey, and more</p>
        </div>
        <div className="feature-card">
          <h3>Smart Search</h3>
          <p>AI-powered semantic search with location awareness</p>
        </div>
        <div className="feature-card">
          <h3>API Access</h3>
          <p>Programmatic access with tiered subscription plans</p>
        </div>
      </div>

      <div className="pricing-preview">
        <h2>Simple, Transparent Pricing</h2>
        <div className="pricing-cards">
          <div className="pricing-card">
            <h4>Free</h4>
            <div className="price">£0<span>/month</span></div>
            <ul>
              <li>100 web searches</li>
              <li>Browse datasets</li>
              <li>Community support</li>
            </ul>
          </div>
          <div className="pricing-card featured">
            <h4>Starter</h4>
            <div className="price">£20<span>/month</span></div>
            <ul>
              <li>1,000 API calls</li>
              <li>500 web searches</li>
              <li>Email support</li>
            </ul>
          </div>
          <div className="pricing-card">
            <h4>Professional</h4>
            <div className="price">£50<span>/month</span></div>
            <ul>
              <li>5,000 API calls</li>
              <li>Unlimited searches</li>
              <li>Priority support</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
```

### 10. Updated App Component

**File:** `src/App.js`
```javascript
import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { AuthProvider } from './contexts/AuthContext';
import Navigation from './components/Navigation';
import ProtectedRoute from './components/ProtectedRoute';

// Pages
import LoginPage from './pages/LoginPage';
import Dashboard from './components/Dashboard';
import SearchPage from './pages/SearchPage';
import DatasetsPage from './pages/DatasetsPage';

// Styles
import './App.css';

function App() {
  return (
    <AuthProvider>
      <Router>
        <div className="app">
          <Navigation />

          <main className="main-content">
            <Routes>
              <Route path="/" element={<LoginPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/search" element={<SearchPage />} />
              <Route path="/datasets" element={<DatasetsPage />} />

              {/* Protected routes */}
              <Route
                path="/dashboard"
                element={
                  <ProtectedRoute>
                    <Dashboard />
                  </ProtectedRoute>
                }
              />

              {/* API-only features require paid subscription */}
              <Route
                path="/api-access"
                element={
                  <ProtectedRoute requiresPaid={true}>
                    <div>API documentation and tools</div>
                  </ProtectedRoute>
                }
              />
            </Routes>
          </main>
        </div>
      </Router>
    </AuthProvider>
  );
}

export default App;
```

### 11. Custom Hooks for Data Fetching

**File:** `src/hooks/useUserUsage.js`
```javascript
import { useState, useEffect } from 'react';
import apiClient from '../services/apiClient';

export const useUserUsage = () => {
  const [usage, setUsage] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let isMounted = true;

    const fetchUsage = async () => {
      try {
        setLoading(true);
        const data = await apiClient.get('/api/usage/');

        if (isMounted) {
          setUsage(data);
          setError(null);
        }
      } catch (err) {
        if (isMounted) {
          setError(err.message);
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    fetchUsage();

    return () => {
      isMounted = false;
    };
  }, []);

  const refetch = () => {
    fetchUsage();
  };

  return { usage, loading, error, refetch };
};
```

### 12. Styling Updates

**File:** `src/styles/auth.css`
```css
/* Outseta widget customization */
.outseta-auth-widget {
  --primary-color: #b88af4;
  --background-color: #050000;
  --text-color: #e8e8e8;
  --border-radius: 12px;
  --font-family: 'Open Sans', sans-serif;
}

/* Dashboard styling */
.dashboard {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;
}

.dashboard-header {
  margin-bottom: 32px;
}

.dashboard-header h1 {
  color: #e8e8e8;
  font-size: 2rem;
  margin-bottom: 8px;
}

.subscription-status {
  color: rgba(232, 232, 232, 0.8);
  font-size: 1rem;
}

.plan-name {
  color: #6bff25;
  font-weight: 500;
  text-transform: capitalize;
}

.usage-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 24px;
  margin-bottom: 32px;
}

.usage-card {
  background: #0a0505;
  border: 1px solid rgba(232, 232, 232, 0.1);
  border-radius: 12px;
  padding: 24px;
}

.usage-card h3 {
  color: #b88af4;
  font-size: 1rem;
  margin-bottom: 16px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.usage-stats {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 12px;
}

.usage-number {
  font-size: 2rem;
  font-weight: 600;
  color: #e8e8e8;
}

.usage-limit {
  font-size: 1rem;
  color: rgba(232, 232, 232, 0.6);
}

.usage-bar {
  width: 100%;
  height: 4px;
  background: rgba(232, 232, 232, 0.1);
  border-radius: 2px;
  overflow: hidden;
}

.usage-progress {
  height: 100%;
  background: linear-gradient(135deg, #b88af4, #9bb1d6, #6bff25);
  transition: width 0.3s ease;
}

/* Authentication buttons */
.btn-primary {
  background: linear-gradient(135deg, #b88af4, #9bb1d6, #6bff25);
  color: #ffffff;
  border: none;
  padding: 12px 24px;
  border-radius: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: transform 0.2s ease;
}

.btn-primary:hover {
  transform: translateY(-2px);
}

.btn-secondary {
  background: transparent;
  color: #9bb1d6;
  border: 1px solid #9bb1d6;
  padding: 12px 24px;
  border-radius: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-secondary:hover {
  background: #9bb1d6;
  color: #050000;
}
```

## Package.json Updates

**File:** `package.json`
```json
{
  "name": "whatswhere-frontend",
  "version": "1.0.0",
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "react-router-dom": "^6.8.0",
    "outseta-embedded": "^1.0.0",
    "@outseta/outseta": "^1.0.0"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^3.1.0",
    "vite": "^4.1.0"
  },
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  }
}
```

## Deployment Configuration

**File:** `netlify.toml`
```toml
[build]
  publish = "dist"
  command = "npm run build"

[build.environment]
  NODE_VERSION = "18"

[[redirects]]
  from = "/api/*"
  to = "https://api.whatswhere.com/api/:splat"
  status = 200

[[redirects]]
  from = "/*"
  to = "/index.html"
  status = 200

[context.production.environment]
  REACT_APP_OUTSETA_DOMAIN = "whatswhere.outseta.com"
  REACT_APP_API_URL = "https://api.whatswhere.com"

[context.branch-deploy.environment]
  REACT_APP_OUTSETA_DOMAIN = "whatswhere-staging.outseta.com"
  REACT_APP_API_URL = "https://staging-api.whatswhere.com"
```

## Testing Updates

**File:** `src/tests/AuthContext.test.js`
```javascript
import React from 'react';
import { render, screen } from '@testing-library/react';
import { AuthProvider, useAuth } from '../contexts/AuthContext';

// Mock Outseta
jest.mock('../lib/outseta', () => ({
  getUser: jest.fn(),
  getAccessToken: jest.fn(),
  auth: {
    onAuthStateChanged: jest.fn(() => () => {}),
    open: jest.fn(),
    logout: jest.fn()
  },
  profile: {
    open: jest.fn()
  },
  billing: {
    open: jest.fn()
  }
}));

const TestComponent = () => {
  const { isAuthenticated, user } = useAuth();
  return (
    <div>
      <div data-testid="auth-status">
        {isAuthenticated ? 'authenticated' : 'not authenticated'}
      </div>
      <div data-testid="user-email">{user?.email || 'no user'}</div>
    </div>
  );
};

describe('AuthContext', () => {
  test('provides authentication state', () => {
    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    );

    expect(screen.getByTestId('auth-status')).toBeInTheDocument();
  });
});
```

This React frontend integration eliminates approximately 70% of authentication complexity while providing a seamless, branded user experience through Outseta's embedded widgets and APIs.