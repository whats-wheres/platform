# WhatsWhere Supabase Authentication Integration Plan

## Overview

This document outlines the complete integration plan for replacing Django authentication with Supabase Auth in the WhatsWhere geospatial data platform. Since there are **no existing users**, this is a clean implementation without migration complexity.

## Current State Analysis

- **No existing Supabase integration** - fresh implementation needed
- **Existing Django auth system** with comprehensive user management
- **React frontend** with Django authentication context
- **JWT cookie-based authentication** currently in place
- **No user data to migrate** - clean slate implementation

## Phase 1: Supabase Project Setup (Day 1-2)

### 1.1 Create Supabase Project
- Sign up/create project at https://supabase.com
- Configure authentication settings:
  - Enable email confirmation (matches current flow)
  - Set up email templates for verification
  - Configure redirect URLs for your domain

### 1.2 Database Schema Design
Create user profile table in Supabase:
```sql
-- User profiles linked to Supabase auth.users
CREATE TABLE public.user_profiles (
  id UUID REFERENCES auth.users ON DELETE CASCADE PRIMARY KEY,
  full_name TEXT,
  email TEXT UNIQUE NOT NULL,
  organisation TEXT,
  job_title TEXT,
  industry TEXT,
  company_size TEXT,

  -- Subscription management
  subscription_tier TEXT DEFAULT 'free',
  subscription_status TEXT DEFAULT 'active',
  subscription_expires TIMESTAMP WITH TIME ZONE,
  api_key TEXT UNIQUE, -- Generate in app, not Django

  -- Usage limits
  monthly_search_limit INTEGER DEFAULT 100,
  monthly_api_limit INTEGER DEFAULT 0,

  -- Preferences
  theme_preference TEXT DEFAULT 'light',
  email_notifications BOOLEAN DEFAULT true,
  marketing_consent BOOLEAN DEFAULT false,

  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Enable Row Level Security
ALTER TABLE user_profiles ENABLE ROW LEVEL SECURITY;

-- Users can only access their own profile
CREATE POLICY "Users can view own profile"
  ON user_profiles FOR SELECT
  USING (auth.uid() = id);

CREATE POLICY "Users can update own profile"
  ON user_profiles FOR UPDATE
  USING (auth.uid() = id);

-- Auto-create profile when user signs up
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS trigger AS $$
BEGIN
  INSERT INTO public.user_profiles (id, email, full_name, api_key)
  VALUES (
    NEW.id,
    NEW.email,
    COALESCE(NEW.raw_user_meta_data->>'full_name', NEW.email),
    'gis_' || substr(NEW.id::text, 1, 24) -- Generate API key similar to current system
  );
  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Trigger to call function on user creation
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();
```

### 1.3 Environment Configuration
Add to your environment files:
```env
# Supabase Configuration
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
SUPABASE_JWT_SECRET=your-jwt-secret

# Frontend
REACT_APP_SUPABASE_URL=https://your-project-ref.supabase.co
REACT_APP_SUPABASE_ANON_KEY=your-anon-key
```

### 1.4 Email Templates Configuration

#### Set Up Email Templates
Navigate to Supabase Dashboard → **Authentication** → **Email Templates** and configure:

**Email Templates Located At**: `G:\whatswhere\docs\email-templates\`
- `confirm-signup.html` - Email verification for new user registration
- `magic-link.html` - Passwordless sign-in via email link
- `reset-password.html` - Password reset functionality
- `change-email.html` - Confirm new email address

#### Brand-Compliant Features:
- WhatsWhere brand colours and typography
- Gradient CTA buttons matching brand guidelines
- Professional layout with proper spacing
- Accessibility compliant (AAA contrast ratios)

#### Redirect URLs Configuration
**Site URL**: `https://www.whatswhere.com`

**Redirect URLs**:
```
http://localhost:3000
http://localhost:3000/auth/callback
https://www.whatswhere.com
https://www.whatswhere.com/auth/callback
https://app.whatswhere.com
https://app.whatswhere.com/auth/callback
```

## Phase 2: Django Backend Integration (Day 3-5)

### 2.1 Install Python Dependencies
```bash
pip install supabase python-jose[cryptography]
```

### 2.2 Create Supabase JWT Authentication Middleware
Create `api/core/auth/supabase_auth.py`:
```python
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from jose import jwt, JWTError
from django.conf import settings

class SupabaseJWTAuthentication(BaseAuthentication):
    def authenticate(self, request):
        token = self.get_token_from_header(request)
        if not token:
            return None

        try:
            payload = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=['HS256'],
                audience='authenticated'
            )

            user_id = payload.get('sub')
            email = payload.get('email')

            user = SupabaseUser(user_id, email, payload)
            return (user, token)

        except JWTError:
            raise AuthenticationFailed('Invalid token')

    def get_token_from_header(self, request):
        auth = request.META.get('HTTP_AUTHORIZATION')
        if not auth or not auth.startswith('Bearer '):
            return None
        return auth.split(' ')[1]

class SupabaseUser:
    def __init__(self, user_id, email, payload):
        self.id = user_id
        self.email = email
        self.is_authenticated = True
        self.is_anonymous = False
        self.payload = payload

    @property
    def is_active(self):
        return True
```

### 2.3 Update Django Settings
Modify `settings.py`:
```python
# Replace Django authentication
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'core.auth.supabase_auth.SupabaseJWTAuthentication',
    ],
    # ... rest of settings
}

# Supabase configuration
SUPABASE_URL = os.getenv('SUPABASE_URL')
SUPABASE_ANON_KEY = os.getenv('SUPABASE_ANON_KEY')
SUPABASE_SERVICE_ROLE_KEY = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
SUPABASE_JWT_SECRET = os.getenv('SUPABASE_JWT_SECRET')
```

### 2.4 Create User Profile Management Views
Create `api/users/supabase_views.py`:
```python
from rest_framework.views import APIView
from rest_framework.response import Response
from supabase import create_client
from django.conf import settings

class SupabaseProfileView(APIView):
    def get(self, request):
        """Get user profile from Supabase"""
        supabase = create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)

        try:
            result = supabase.table('user_profiles').select('*').eq('id', request.user.id).execute()
            if result.data:
                return Response(result.data[0])
            else:
                return Response({'error': 'Profile not found'}, status=404)
        except Exception as e:
            return Response({'error': str(e)}, status=500)

    def put(self, request):
        """Update user profile in Supabase"""
        supabase = create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)

        try:
            result = supabase.table('user_profiles').update(request.data).eq('id', request.user.id).execute()
            return Response(result.data[0] if result.data else {'success': True})
        except Exception as e:
            return Response({'error': str(e)}, status=500)
```

### 2.5 Remove Django User Components
Since you have no users, simply:
- Remove the entire `users` app from `INSTALLED_APPS`
- Remove users URLs from main `urls.py`
- Remove any user-related database tables/migrations

## Phase 3: React Frontend Integration (Day 6-8)

### 3.1 Install Frontend Dependencies
```bash
npm install @supabase/supabase-js
```

### 3.2 Create Supabase Client
Create `frontend/src/lib/supabase.js`:
```javascript
import { createClient } from '@supabase/supabase-js'

const supabaseUrl = process.env.REACT_APP_SUPABASE_URL
const supabaseAnonKey = process.env.REACT_APP_SUPABASE_ANON_KEY

export const supabase = createClient(supabaseUrl, supabaseAnonKey)
```

### 3.3 Replace Auth Context
Update `frontend/src/contexts/AuthContext.js`:
```javascript
import { createContext, useContext, useEffect, useState } from 'react'
import { supabase } from '../lib/supabase'

const AuthContext = createContext({})

export const useAuth = () => {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null)
  const [session, setSession] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    // Get initial session
    supabase.auth.getSession().then(({ data: { session } }) => {
      setSession(session)
      setUser(session?.user ?? null)
      setLoading(false)
    })

    // Listen for auth changes
    const { data: { subscription } } = supabase.auth.onAuthStateChange(
      async (event, session) => {
        setSession(session)
        setUser(session?.user ?? null)
        setLoading(false)
      }
    )

    return () => subscription.unsubscribe()
  }, [])

  const signUp = async (email, password, options = {}) => {
    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options
    })
    return { data, error }
  }

  const signIn = async (email, password) => {
    const { data, error } = await supabase.auth.signInWithPassword({
      email,
      password
    })
    return { data, error }
  }

  const signOut = async () => {
    const { error } = await supabase.auth.signOut()
    return { error }
  }

  const value = {
    user,
    session,
    loading,
    signUp,
    signIn,
    signOut
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}
```

### 3.4 Create Registration Component
Replace your existing registration form with:
```javascript
import { useState } from 'react'
import { useAuth } from '../../contexts/AuthContext'

export const SignUpForm = () => {
  const [formData, setFormData] = useState({
    email: '',
    password: '',
    firstName: '',
    lastName: '',
    organisation: ''
  })
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')

  const { signUp } = useAuth()

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)

    const { data, error } = await signUp(formData.email, formData.password, {
      data: {
        first_name: formData.firstName,
        last_name: formData.lastName,
        full_name: `${formData.firstName} ${formData.lastName}`,
        organisation: formData.organisation
      }
    })

    if (error) {
      setMessage(error.message)
    } else {
      setMessage('Registration successful! Please check your email to verify your account.')
    }
    setLoading(false)
  }

  return (
    <form onSubmit={handleSubmit}>
      <input
        type="text"
        placeholder="First Name"
        value={formData.firstName}
        onChange={(e) => setFormData({...formData, firstName: e.target.value})}
        required
      />
      <input
        type="text"
        placeholder="Last Name"
        value={formData.lastName}
        onChange={(e) => setFormData({...formData, lastName: e.target.value})}
        required
      />
      <input
        type="text"
        placeholder="Organisation (Optional)"
        value={formData.organisation}
        onChange={(e) => setFormData({...formData, organisation: e.target.value})}
      />
      <input
        type="email"
        placeholder="Email"
        value={formData.email}
        onChange={(e) => setFormData({...formData, email: e.target.value})}
        required
      />
      <input
        type="password"
        placeholder="Password (8+ characters)"
        value={formData.password}
        onChange={(e) => setFormData({...formData, password: e.target.value})}
        required
      />
      <button type="submit" disabled={loading}>
        {loading ? 'Creating Account...' : 'Sign Up'}
      </button>
      {message && <div className="message">{message}</div>}
    </form>
  )
}
```

### 3.5 Create Auth Callback Component
Create `frontend/src/pages/AuthCallback.js`:
```javascript
import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { supabase } from '../lib/supabase'

export const AuthCallback = () => {
  const navigate = useNavigate()

  useEffect(() => {
    const handleAuthCallback = async () => {
      try {
        const { data, error } = await supabase.auth.getSession()

        if (error) {
          console.error('Auth callback error:', error)
          navigate('/login?error=callback_failed')
          return
        }

        if (data.session) {
          // User is authenticated, redirect to dashboard
          navigate('/dashboard')
        } else {
          // No session, redirect to login
          navigate('/login')
        }
      } catch (error) {
        console.error('Auth callback error:', error)
        navigate('/login?error=callback_failed')
      }
    }

    handleAuthCallback()
  }, [navigate])

  return (
    <div className="auth-callback">
      <div className="loading">
        <p>Completing sign in...</p>
        {/* Add your loading spinner here */}
      </div>
    </div>
  )
}
```

### 3.6 Update API Requests
Update your API utility to include Supabase tokens:
```javascript
import { supabase } from '../lib/supabase'

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000'

export const apiRequest = async (endpoint, options = {}) => {
  // Get current session token
  const { data: { session } } = await supabase.auth.getSession()

  const config = {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(session?.access_token && {
        'Authorization': `Bearer ${session.access_token}`
      }),
      ...options.headers,
    },
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, config)

  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }

  return response.json()
}
```

### 3.7 Add Router Configuration
Update your React Router to include auth callback:
```javascript
import { AuthCallback } from '../pages/AuthCallback'

// In your router configuration
<Route path="/auth/callback" element={<AuthCallback />} />
```

## Phase 4: Testing & Validation (Day 9-10)

### 4.1 Testing Checklist
- [ ] User registration creates account in Supabase
- [ ] Email verification works with brand templates
- [ ] User login/logout functions correctly
- [ ] API endpoints authenticate with Supabase JWT
- [ ] User profile data saves to Supabase
- [ ] Password reset functionality works
- [ ] Auth callback handling functions
- [ ] Session persistence works

### 4.2 Brand Validation
- [ ] Email templates use correct brand colours
- [ ] Typography matches brand guidelines
- [ ] Logo displays correctly in emails
- [ ] CTA buttons use brand gradient
- [ ] Email layout is mobile-responsive

### 4.3 Security Validation
- [ ] JWT tokens are validated correctly
- [ ] Row Level Security policies work
- [ ] User can only access own data
- [ ] Password requirements are enforced
- [ ] Email verification is required

## Phase 5: Production Deployment (Day 11-14)

### 5.1 Environment Setup
- Configure production Supabase project
- Set up proper email templates and SMTP
- Configure domain verification
- Update environment variables

### 5.2 Deployment Checklist
- [ ] Production environment variables set
- [ ] Domain verification configured
- [ ] Email deliverability tested
- [ ] HTTPS redirect URLs configured
- [ ] Database policies verified
- [ ] Performance monitoring enabled

### 5.3 Go-Live Verification
- [ ] User registration flow works end-to-end
- [ ] Email delivery is reliable
- [ ] API authentication functions
- [ ] Error handling is appropriate
- [ ] Documentation is updated

## Benefits of This Implementation

### 1. **No Migration Complexity**
- Fresh start with modern authentication
- No data migration required
- Clean implementation

### 2. **Better Security**
- Industry-standard authentication
- Built-in security best practices
- Automatic security updates

### 3. **Reduced Maintenance**
- No custom authentication code to maintain
- Supabase handles security patches
- Built-in monitoring and analytics

### 4. **Modern Features**
- Social login ready
- MFA support built-in
- Magic link authentication
- Real-time user presence

### 5. **Scalability**
- Automatically scales with usage
- Global edge network
- High availability

### 6. **Compliance Ready**
- GDPR compliant by default
- SOC 2 Type II certified
- Privacy-first approach

## Support and Maintenance

### Documentation
- Email templates stored at: `G:\whatswhere\docs\email-templates\`
- Integration plan: `G:\whatswhere\docs\supabase-integration-plan.md`
- Brand guidelines: `G:\whatswhere\docs\design\brand-guidelines.md`

### Monitoring
- Supabase Dashboard for user analytics
- Authentication metrics and logs
- Error tracking and alerts

### Updates
- Email templates versioned in documentation
- Environment configuration documented
- Rollback procedures documented

This implementation provides a production-ready, scalable, and secure authentication system that maintains your brand identity while reducing maintenance overhead.