# User Dashboard System

## Overview

Comprehensive React-based user dashboard providing usage analytics, subscription management, API key administration, and account settings with a modern, responsive interface.

## Architecture

### Component Structure
```
Dashboard/
├── UserDashboard.js         # Main dashboard container
├── UsageStats.js           # Current usage display with progress bars
├── UsageHistory.js         # Historical analytics and API logs
├── SubscriptionManager.js  # Plan management and billing
├── APIKeyManager.js        # API key administration
└── AccountSettings.js      # Profile and security settings

Auth/
├── LoginForm.js           # Authentication modal
├── RegisterForm.js        # User registration modal
└── contexts/
    └── AuthContext.js     # Authentication state management
```

### State Management
- **AuthContext**: Centralized authentication state with JWT token management
- **Local State**: Component-specific state for forms and UI interactions
- **API Integration**: Direct API calls with error handling and loading states

## Core Components

### 1. UserDashboard.js
Main dashboard container with tabbed navigation:

**Features:**
- **Multi-tab Interface**: Overview, Usage Analytics, Subscription, API Keys, Settings
- **User Profile Display**: Name, subscription tier, verification status
- **Quick Actions**: Contextual buttons for common tasks
- **Responsive Design**: Mobile-friendly layout with adaptive navigation

**Key Sections:**
- **Overview Tab**: Quick stats cards and usage summary
- **Navigation**: Tab-based interface with icons and labels
- **Header**: User greeting with subscription status indicators
- **Quick Actions**: Contextual cards for verification, upgrades, documentation

### 2. UsageStats.js
Real-time usage monitoring with visual progress indicators:

**Features:**
- **Progress Bars**: Color-coded usage visualization (green/blue/yellow/red)
- **Usage Types**: Searches, API calls, exports with separate tracking
- **Limit Display**: Current vs. limit with percentage calculations
- **Visual Indicators**: Icons and color coding for different usage levels
- **Refresh Button**: Manual data refresh capability

**Progress Bar Logic:**
```javascript
const getProgressColor = () => {
  if (unlimited) return 'bg-green-500';
  if (percentage >= 90) return 'bg-red-500';
  if (percentage >= 75) return 'bg-yellow-500';
  return 'bg-blue-500';
};
```

### 3. UsageHistory.js
Historical analytics with detailed breakdowns:

**Features:**
- **Monthly History**: Last 12 months of aggregated usage data
- **API Logs**: Recent API requests with filtering capabilities
- **Date Range Filtering**: Custom date range selection for API logs
- **Status Badges**: Color-coded HTTP status indicators
- **Method Badges**: Request method visualization (GET/POST/PUT/DELETE)
- **Detailed Tables**: Sortable columns with comprehensive data

**Data Views:**
- **Monthly Aggregates**: Usage by month with percentage indicators
- **API Request Logs**: Individual request details with timestamps
- **Filtering**: Date range selection with apply button

### 4. SubscriptionManager.js
Comprehensive subscription and billing management:

**Features:**
- **Current Plan Display**: Active subscription with expiration dates
- **Plan Comparison**: Side-by-side tier comparison with features
- **Upgrade/Downgrade**: Action buttons with tier logic
- **Billing Information**: Payment methods and billing history
- **Support Section**: Documentation and contact links

**Tier Comparison:**
```javascript
const tiers = [
  {
    id: 'free',
    name: 'Free',
    price: '$0',
    features: ['100 searches/month', 'Basic access', 'Community support'],
    limitations: ['No API access', 'Limited exports']
  },
  // Pro and Enterprise tiers...
];
```

### 5. APIKeyManager.js
API key administration with security features:

**Features:**
- **Key Display**: Masked API key with show/hide toggle
- **Copy to Clipboard**: One-click key copying with feedback
- **Key Regeneration**: Secure key refresh with confirmation
- **Usage Instructions**: Code examples in multiple languages
- **Security Notices**: Best practices and warnings
- **Documentation Links**: API reference and getting started guides

**Code Examples:**
- **cURL**: Command line examples with headers
- **JavaScript**: Fetch API implementation
- **Python**: Requests library examples

### 6. AccountSettings.js
Profile management and security configuration:

**Features:**
- **Multi-section Interface**: Profile, Security, Notifications, Privacy
- **Profile Updates**: Name and contact information editing
- **Email Verification**: Status display with resend capability
- **Security Settings**: Password change and 2FA options
- **Notification Preferences**: Granular email notification controls
- **Data Management**: Download and deletion options

**Notification Categories:**
- **Usage Alerts**: Limit warnings and usage notifications
- **Billing Updates**: Payment and subscription notifications
- **Security Alerts**: Account security notifications
- **Product Updates**: Feature announcements

## Authentication System

### AuthContext Provider
Centralized authentication state management:

**Features:**
- **JWT Token Management**: Automatic refresh and storage
- **User State**: Profile data and authentication status
- **Login/Register**: Authentication methods with error handling
- **Auto-refresh**: Background token renewal
- **Secure Storage**: localStorage with error handling

**Token Management:**
```javascript
useEffect(() => {
  if (!token || !refreshToken) return;
  
  // Refresh token 5 minutes before expiry
  const refreshInterval = setInterval(() => {
    refreshAccessToken();
  }, 55 * 60 * 1000); // 55 minutes
  
  return () => clearInterval(refreshInterval);
}, [token, refreshToken]);
```

### Authentication Forms

#### LoginForm.js
Modal-based login interface:

**Features:**
- **Username/Email Login**: Flexible authentication
- **Remember Me**: Persistent login option
- **Password Reset**: Forgot password functionality
- **Alternative Auth**: API key and SSO options
- **Error Handling**: Clear error messages and validation

#### RegisterForm.js
Comprehensive registration form:

**Features:**
- **Multi-step Validation**: Real-time form validation
- **Password Strength**: Requirements and confirmation
- **Terms Acceptance**: Required legal agreement
- **Welcome Benefits**: Clear value proposition
- **Email Verification**: Post-registration flow
- **Success Confirmation**: Clear next steps

## Data Integration

### API Endpoints
Dashboard components integrate with backend APIs:

```javascript
// User Profile
GET /api/users/profile/
PATCH /api/users/profile/

// Usage Statistics
GET /api/users/usage-stats/
GET /api/users/api-usage/

// Authentication
POST /api/users/login/
POST /api/users/register/
POST /api/users/token/refresh/

// API Key Management
POST /api/users/refresh-api-key/
```

### Error Handling
Consistent error handling across components:

```javascript
const fetchUserData = async () => {
  try {
    setLoading(true);
    const response = await fetch('/api/users/profile/', {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    
    if (!response.ok) {
      throw new Error('Failed to fetch user data');
    }
    
    const data = await response.json();
    setUserProfile(data);
  } catch (err) {
    setError(err.message);
  } finally {
    setLoading(false);
  }
};
```

## UI/UX Design

### Design System
Consistent design language throughout:

**Colors:**
- **Primary**: Blue (#2563eb) for actions and navigation
- **Success**: Green (#10b981) for positive states
- **Warning**: Yellow (#f59e0b) for caution states
- **Error**: Red (#ef4444) for error states
- **Gray**: (#6b7280) for secondary text and borders

**Typography:**
- **Headings**: Bold, clear hierarchy
- **Body Text**: Readable sans-serif
- **Code**: Monospace font for technical content

**Components:**
- **Cards**: White background with subtle shadows
- **Buttons**: Rounded corners with hover states
- **Forms**: Clear labels with focus indicators
- **Tables**: Striped rows with hover effects

### Responsive Design
Mobile-first approach with breakpoints:

```css
/* Mobile First */
.grid { grid-template-columns: 1fr; }

/* Tablet */
@media (min-width: 768px) {
  .grid { grid-template-columns: repeat(2, 1fr); }
}

/* Desktop */
@media (min-width: 1024px) {
  .grid { grid-template-columns: repeat(4, 1fr); }
}
```

### Accessibility Features
WCAG 2.1 AA compliance:

- **Keyboard Navigation**: Tab order and focus indicators
- **Screen Reader Support**: Proper ARIA labels
- **Color Contrast**: 4.5:1 minimum ratio
- **Font Sizes**: Scalable text with relative units
- **Focus Management**: Logical tab order

## Security Considerations

### Client-Side Security
- **Token Storage**: Secure localStorage usage
- **API Key Display**: Masked by default with show/hide
- **Form Validation**: Client and server-side validation
- **CSRF Protection**: Proper header handling

### Data Protection
- **Sensitive Information**: Never log or expose secrets
- **API Keys**: Masked display with regeneration warnings
- **Personal Data**: Minimal storage with user control
- **Session Management**: Automatic logout on token expiry

## Performance Optimization

### Code Splitting
Lazy loading for better performance:

```javascript
const UserDashboard = React.lazy(() => import('./Dashboard/UserDashboard'));
const LoginForm = React.lazy(() => import('./Auth/LoginForm'));
```

### Caching Strategy
- **API Responses**: Short-term caching for usage stats
- **User Profile**: Persistent storage with updates
- **Static Assets**: Browser caching for images and icons

### Bundle Optimization
- **Tree Shaking**: Remove unused code
- **Minification**: Compressed production builds
- **Asset Optimization**: Optimized images and fonts

## Testing Strategy

### Unit Tests
Component-level testing:

```javascript
describe('UsageStats Component', () => {
  test('renders usage bars correctly', () => {
    render(<UsageStats userProfile={mockProfile} />);
    expect(screen.getByText('Searches')).toBeInTheDocument();
  });
  
  test('shows unlimited correctly', () => {
    const unlimited = { ...mockProfile, monthly_search_limit: -1 };
    render(<UsageStats userProfile={unlimited} />);
    expect(screen.getByText('Unlimited')).toBeInTheDocument();
  });
});
```

### Integration Tests
API integration testing:

```javascript
describe('Dashboard API Integration', () => {
  test('fetches user profile on load', async () => {
    jest.spyOn(global, 'fetch').mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockUserProfile)
    });
    
    render(<UserDashboard />);
    await waitFor(() => {
      expect(screen.getByText('Pro Tier')).toBeInTheDocument();
    });
  });
});
```

### E2E Tests
Full user flow testing:

```javascript
describe('User Dashboard Flow', () => {
  test('user can view usage stats and upgrade', () => {
    cy.login('testuser', 'password');
    cy.visit('/dashboard');
    cy.get('[data-testid="usage-stats"]').should('be.visible');
    cy.get('[data-testid="upgrade-button"]').click();
    cy.url().should('include', '/pricing');
  });
});
```

## Deployment Configuration

### Environment Variables
Required configuration:

```bash
# API Configuration
REACT_APP_API_BASE_URL=https://api.whatswhere.com
REACT_APP_FRONTEND_URL=https://whatswhere.com

# Authentication
REACT_APP_JWT_REFRESH_MARGIN=300000  # 5 minutes in ms

# Features
REACT_APP_ENABLE_SSO=true
REACT_APP_ENABLE_API_KEY_AUTH=true
```

### Build Configuration
Production build settings:

```javascript
// webpack.config.js
module.exports = {
  optimization: {
    splitChunks: {
      chunks: 'all',
      cacheGroups: {
        vendor: {
          test: /[\\/]node_modules[\\/]/,
          name: 'vendors',
          chunks: 'all',
        },
        dashboard: {
          test: /[\\/]src[\\/]components[\\/]Dashboard[\\/]/,
          name: 'dashboard',
          chunks: 'all',
        }
      }
    }
  }
};
```

## Future Enhancements

### Planned Features
- **Real-time Updates**: WebSocket integration for live usage data
- **Advanced Analytics**: Charts and graphs for usage trends
- **Team Management**: Multi-user account administration
- **Custom Dashboards**: User-configurable widget layouts
- **Mobile App**: React Native mobile application
- **Webhooks**: Real-time notifications for usage events

### Technical Improvements
- **Performance**: Virtual scrolling for large data sets
- **Offline Support**: Service worker for offline functionality
- **Progressive Web App**: PWA features for mobile experience
- **Advanced Caching**: Redis integration for faster responses

### User Experience
- **Onboarding**: Interactive tutorial for new users
- **Help System**: Contextual help and tooltips
- **Customization**: Theme selection and layout preferences
- **Keyboard Shortcuts**: Power user efficiency features

## Documentation Links

- **Component API**: Detailed props and methods documentation
- **Style Guide**: Design system and component library
- **Testing Guide**: Testing patterns and best practices
- **Deployment Guide**: Production deployment instructions
- **Contributing**: Development workflow and standards