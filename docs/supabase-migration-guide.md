# WhatsWhere Supabase Authentication Migration Guide

## Overview

This guide provides step-by-step instructions for migrating from Django's built-in authentication to Supabase authentication while preserving all existing functionality and adding new features.

## Pre-Migration Checklist

- [ ] Django project is running locally
- [ ] React frontend is working with current Django auth
- [ ] Database backups are available
- [ ] Development environment is set up

## Phase 1: Supabase Project Setup

### 1.1 Create Supabase Project

1. Go to [https://supabase.com](https://supabase.com) and create an account
2. Create a new project:
   - **Project Name**: `whatswhere-production` (or similar)
   - **Database Password**: Use a strong password
   - **Region**: Choose closest to your users (UK/EU recommended)

### 1.2 Gather Configuration Details

After project creation, collect these values from Settings → API:

```env
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_ANON_KEY=your-anon-key-here
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key-here
SUPABASE_JWT_SECRET=your-jwt-secret-here
```

### 1.3 Configure Authentication Settings

In Supabase Dashboard → Authentication → Settings:

#### Site URL
```
https://www.whatswhere.com
```

#### Redirect URLs
```
http://localhost:3000
http://localhost:3000/auth/callback
https://www.whatswhere.com
https://www.whatswhere.com/auth/callback
https://app.whatswhere.com
https://app.whatswhere.com/auth/callback
```

#### Email Templates
1. Go to Authentication → Email Templates
2. Use the existing branded templates from `G:\whatswhere\docs\email-templates\`
3. Upload the `confirm-signup.html` template for email verification

## Phase 2: Database Schema Setup

### 2.1 Run Schema Creation Script

1. Open Supabase Dashboard → SQL Editor
2. Copy and paste the complete schema from:
   ```
   G:\whatswhere\docs\database\supabase-schema.sql
   ```
3. Execute the script
4. Verify all tables and policies were created successfully

### 2.2 Test Database Functions

Run these test queries to verify setup:

```sql
-- Test user profile creation trigger
SELECT * FROM auth.users LIMIT 1;

-- Test RLS policies
SET ROLE anon;
SELECT * FROM user_profiles; -- Should return no results

-- Reset role
RESET ROLE;
```

## Phase 3: Backend Integration

### 3.1 Install Dependencies

```bash
cd G:\whatswhere\gis_data_platform\api
pip install supabase python-jose[cryptography]
```

### 3.2 Update Django Settings

Add to your `settings.py`:

```python
# Supabase Configuration
SUPABASE_URL = os.getenv('SUPABASE_URL', '')
SUPABASE_ANON_KEY = os.getenv('SUPABASE_ANON_KEY', '')
SUPABASE_SERVICE_ROLE_KEY = os.getenv('SUPABASE_SERVICE_ROLE_KEY', '')
SUPABASE_JWT_SECRET = os.getenv('SUPABASE_JWT_SECRET', '')
SUPABASE_REQUIRE_EMAIL_CONFIRMATION = True

# Update REST Framework authentication
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'core.auth.supabase_auth.SupabaseJWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',  # Keep for admin
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    # ... rest of your settings
}
```

### 3.3 Update Main URLs

In your main `urls.py`:

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('core.auth.urls')),  # Add Supabase auth endpoints
    # ... your existing URLs
]
```

### 3.4 Environment Variables

Update your `.env` file:

```env
# Supabase Configuration
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_ANON_KEY=your-anon-key-here
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key-here
SUPABASE_JWT_SECRET=your-jwt-secret-here
```

## Phase 4: Frontend Integration

### 4.1 Install Frontend Dependencies

```bash
cd G:\whatswhere\gis_data_platform\frontend
npm install @supabase/supabase-js
```

### 4.2 Update Environment Variables

Create/update your frontend `.env` file:

```env
REACT_APP_SUPABASE_URL=https://your-project-ref.supabase.co
REACT_APP_SUPABASE_ANON_KEY=your-anon-key-here
REACT_APP_API_BASE_URL=http://localhost/api
```

### 4.3 Update Authentication Context

Replace the existing auth context usage:

1. **Import the new context:**
   ```javascript
   // Replace this import
   import { useAuth } from './components/contexts/AuthContext';

   // With this
   import { useAuth } from './components/contexts/SupabaseAuthContext';
   ```

2. **Update App.js to use the new provider:**
   ```javascript
   import { AuthProvider } from './components/contexts/SupabaseAuthContext';

   function App() {
     return (
       <AuthProvider>
         {/* Your existing app content */}
       </AuthProvider>
     );
   }
   ```

### 4.4 Add Auth Callback Route

Update your React Router configuration:

```javascript
import AuthCallback from './components/auth/AuthCallback';

// Add to your routes
<Route path="/auth/callback" element={<AuthCallback />} />
```

## Phase 5: Data Migration (Optional)

Since your plan states there are no existing users, this section can be skipped. However, if you do have users to migrate:

### 5.1 Export Existing Users

Create a management command to export users:

```bash
python manage.py dumpdata users.userprofile --format=json > user_export.json
```

### 5.2 Import to Supabase

You would need to create users in Supabase and then populate the profile tables. This requires custom migration scripts.

## Phase 6: Testing

### 6.1 Backend API Testing

Test the new authentication endpoints:

```bash
# Test profile endpoint (requires authentication)
curl -H "Authorization: Bearer your-jwt-token" http://localhost/api/auth/profile/

# Test subscription endpoint
curl -H "Authorization: Bearer your-jwt-token" http://localhost/api/auth/subscription/

# Test usage endpoint
curl -H "Authorization: Bearer your-jwt-token" http://localhost/api/auth/usage/
```

### 6.2 Frontend Testing Checklist

- [ ] User registration works
- [ ] Email verification works
- [ ] User login works
- [ ] Password reset works
- [ ] Profile updates work
- [ ] Auth callback handling works
- [ ] API requests include JWT tokens
- [ ] Logout works correctly

### 6.3 GDPR Compliance Testing

- [ ] Data export request works
- [ ] Deletion request works
- [ ] Audit log is populated
- [ ] GDPR summary displays correctly

## Phase 7: Production Deployment

### 7.1 Production Supabase Configuration

1. Create a production Supabase project
2. Update production environment variables
3. Configure production email templates
4. Set up production redirect URLs

### 7.2 Deployment Steps

1. **Deploy backend changes:**
   ```bash
   # Install dependencies
   pip install -r requirements.txt

   # Run database migrations (if any)
   python manage.py migrate

   # Deploy to your hosting platform
   ```

2. **Deploy frontend changes:**
   ```bash
   # Install dependencies
   npm install

   # Build for production
   npm run build

   # Deploy to your hosting platform
   ```

### 7.3 DNS and Domain Configuration

Ensure your production domains are configured in Supabase:
- Update Site URL to production domain
- Update Redirect URLs to production domains
- Verify CORS settings allow your production domain

## Phase 8: Monitoring and Maintenance

### 8.1 Monitoring Setup

1. **Supabase Dashboard**: Monitor authentication metrics
2. **Django Logs**: Monitor authentication errors
3. **Frontend Monitoring**: Track authentication flows

### 8.2 Regular Maintenance Tasks

- [ ] Review audit logs monthly
- [ ] Process data export requests within 30 days
- [ ] Monitor authentication error rates
- [ ] Update email templates as needed

## Rollback Plan

If migration issues occur:

### Backend Rollback
1. Revert Django settings changes
2. Remove Supabase auth URLs
3. Restore original authentication classes

### Frontend Rollback
1. Revert to original AuthContext
2. Remove Supabase dependencies
3. Restore original auth flows

### Database Rollback
- Supabase data can be exported if needed
- Original Django database should remain intact

## Troubleshooting

### Common Issues

#### 1. JWT Token Validation Errors
**Symptoms**: 401 errors on API calls
**Solution**:
- Verify `SUPABASE_JWT_SECRET` is correct
- Check token expiration
- Ensure user is authenticated in frontend

#### 2. CORS Issues
**Symptoms**: Network errors in browser console
**Solution**:
- Verify Supabase redirect URLs include your domain
- Check Django CORS settings
- Ensure proper headers in API requests

#### 3. Email Verification Not Working
**Symptoms**: Users don't receive verification emails
**Solution**:
- Check Supabase email template configuration
- Verify SMTP settings in Supabase
- Check spam folders

#### 4. Database Permission Errors
**Symptoms**: RLS policy violations
**Solution**:
- Verify user ID in JWT matches database queries
- Check RLS policy syntax
- Ensure proper authentication context

### Debug Mode

Enable debug logging by adding to Django settings:

```python
LOGGING = {
    # ... existing logging config
    'loggers': {
        'core.auth': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}
```

## Support

For issues during migration:

1. **Supabase Documentation**: [https://supabase.com/docs](https://supabase.com/docs)
2. **Django REST Framework**: [https://www.django-rest-framework.org/](https://www.django-rest-framework.org/)
3. **Project Documentation**: Check `G:\whatswhere\docs\` for additional guides

## Success Criteria

Migration is complete when:

- [ ] All existing authentication flows work
- [ ] New user registration with email verification works
- [ ] JWT tokens are properly validated
- [ ] User profiles are stored in Supabase
- [ ] GDPR compliance features are functional
- [ ] No authentication-related errors in logs
- [ ] Performance is maintained or improved

---

## Files Created/Modified

This migration creates and modifies the following files:

### New Files Created
- `G:\whatswhere\docs\database\supabase-schema.sql`
- `G:\whatswhere\gis_data_platform\api\core\auth\supabase_auth.py`
- `G:\whatswhere\gis_data_platform\api\core\auth\supabase_client.py`
- `G:\whatswhere\gis_data_platform\api\core\auth\supabase_views.py`
- `G:\whatswhere\gis_data_platform\api\core\auth\gdpr_views.py`
- `G:\whatswhere\gis_data_platform\api\core\auth\urls.py`
- `G:\whatswhere\gis_data_platform\api\core\auth\settings_supabase.py`
- `G:\whatswhere\gis_data_platform\api\core\auth\__init__.py`
- `G:\whatswhere\gis_data_platform\frontend\src\lib\supabase.js`
- `G:\whatswhere\gis_data_platform\frontend\src\components\contexts\SupabaseAuthContext.js`
- `G:\whatswhere\gis_data_platform\frontend\src\components\auth\AuthCallback.js`
- `G:\whatswhere\gis_data_platform\frontend\src\utils\supabaseApi.js`

### Modified Files
- `G:\whatswhere\gis_data_platform\frontend\src\utils\api.js` (Updated for Supabase JWT tokens)

### Existing Files Used
- `G:\whatswhere\docs\email-templates\confirm-signup.html` (Existing branded template)

This comprehensive migration maintains all existing functionality while adding modern authentication, improved security, and GDPR compliance features.