# Pre-Deployment Checklist
**Created: 2025-08-26**
**Status: READY FOR PRODUCTION DEPLOYMENT**

## CRITICAL: Development Override Reversions

### 1. **Stealth Mode Premium Restrictions - RE-ENABLE BEFORE DEPLOYMENT**
**File**: `frontend/src/contexts/ThemeContext.js`

- [ ] **Line 41-44**: Uncomment stealth mode validation check:
  ```javascript
  // Change from:
  // Validate stealth mode access (temporarily disabled for development)
  // if (initialTheme === 'stealth' && (!isAuthenticated || !canUseStealth)) {
  //   initialTheme = 'dark'; // Fallback to dark mode
  // }
  
  // Change to:
  // Validate stealth mode access
  if (initialTheme === 'stealth' && (!isAuthenticated || !canUseStealth)) {
    initialTheme = 'dark'; // Fallback to dark mode
  }
  ```

- [ ] **Line 80-93**: Uncomment premium access check in changeTheme():
  ```javascript
  // Change from:
  // Check stealth mode access (temporarily disabled for development)
  // if (newTheme === 'stealth') {
  //   if (!isAuthenticated) {
  //     setError('Please sign in to access stealth mode');
  //     return;
  //   }
  //   if (!canUseStealth) {
  //     setError('Stealth mode requires premium membership');
  //     if (showUpgradeModal) {
  //       showUpgradeModal();
  //     }
  //     return;
  //   }
  // }
  
  // Change to:
  // Check stealth mode access
  if (newTheme === 'stealth') {
    if (!isAuthenticated) {
      setError('Please sign in to access stealth mode');
      return;
    }
    if (!canUseStealth) {
      setError('Stealth mode requires premium membership');
      if (showUpgradeModal) {
        showUpgradeModal();
      }
      return;
    }
  }
  ```

- [ ] **Line 136**: Change stealth theme availability:
  ```javascript
  // Change from:
  available: true, // Temporarily enabled for development
  
  // Change to:
  available: canUseStealth,
  ```

- [ ] **Line 170**: Change stealth access flag:
  ```javascript
  // Change from:
  canAccessStealth: true, // Temporarily enabled for development
  
  // Change to:
  canAccessStealth: canUseStealth,
  ```

**File**: `frontend/src/components/ThemeToggle.js`

- [ ] **Line 49**: Fix disabled condition for stealth mode:
  ```javascript
  // Change from:
  disabled={isLoading} // Temporarily removed stealth restriction for development
  
  // Change to:
  disabled={isLoading || (isDisabled && themeName === 'stealth')}
  ```

## Security & Environment Configuration

### 2. **Django Settings - CRITICAL**
- [ ] Set `DEBUG=False` in production environment variables
- [ ] Generate new 50-character Django secret key for production:
  ```bash
  python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
  ```
- [ ] Update `ALLOWED_HOSTS` to include only production domains (remove localhost)
- [ ] Update `CORS_ALLOWED_ORIGINS` to include only HTTPS frontend URLs
- [ ] Set strong database passwords (16+ characters with symbols)
- [ ] Remove any development/testing credentials

### 3. **SSL & HTTPS Configuration**
- [ ] Configure SSL certificates (Let's Encrypt recommended)
- [ ] Enable HTTPS redirect in nginx configuration
- [ ] Add HSTS headers after HTTPS is working:
  ```nginx
  add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;
  ```
- [ ] Test SSL configuration with [SSL Labs](https://www.ssllabs.com/ssltest/) (target: A rating)

### 4. **Security Headers**
- [ ] Verify security headers with [Security Headers](https://securityheaders.com/) (target: A rating)
- [ ] Ensure CSP, XSS protection, and security middleware are enabled
- [ ] Test rate limiting on authentication endpoints

## Docker Production Configuration

### 5. **Docker Compose Configuration**
- [ ] Use production Docker Compose files:
  ```bash
  # Deploy with:
  docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
  # OR use deployment script:
  ./scripts/deploy.sh
  ```
- [ ] Verify database ports not exposed in production (base file uses `expose` only)
- [ ] Confirm service names use production naming (`db_platform`, `db_users`, `db_billing`)
- [ ] Set resource limits for all containers (already configured in prod.yml)
- [ ] Enable restart policies (`restart: unless-stopped`)

### 6. **Environment Variables**
**Create production environment file:**
```bash
# Create from template
cp .env.example .env.production

# Required production values:
DJANGO_SECRET_KEY=your-generated-50-character-secret-key
DEBUG=False
PLATFORM_DB_PASSWORD=your-secure-platform-db-password
USERS_DB_PASSWORD=your-secure-users-db-password  
BILLING_DB_PASSWORD=your-secure-billing-db-password
ALLOWED_HOSTS=yourdomain.com
CORS_ALLOWED_ORIGINS=https://yourdomain.com
OS_PREMIUM_ENABLED=false  # Set to true when OS API is ready

# Link to active config
ln -s .env.production .env
```

## Database & Data

### 7. **Database Migrations - PENDING**
**CRITICAL**: OS Downloads API backend is implemented but migrations not run
```bash
# Required before OS Downloads feature works:
docker-compose exec api python manage.py makemigrations datasets
docker-compose exec api python manage.py migrate datasets
```

### 8. **Database Security**
- [ ] Change default database credentials
- [ ] Remove 'postgres' user access, create dedicated app user
- [ ] Set up encrypted database backups
- [ ] Configure PostgreSQL to only accept connections from app containers

## Pending Feature Deployments

### 9. **OS Downloads API Integration** 
**Status**: Backend complete, frontend pending
- [ ] Complete database migration (see item 7)
- [ ] Add environment variable: `OS_API_KEY=your_os_api_key_here`
- [ ] Implement Django REST views for OS API endpoints
- [ ] Create frontend React components for OS data downloads
- [ ] Add "Download OS Data" button integration to map interface

### 10. **Analytics Admin Interface**
**Status**: API endpoints complete, admin interface missing
- [ ] Register Dataset and DatasetViewHistory models in `api/datasets/admin.py`
- [ ] Create Django admin views with analytics dashboard
- [ ] Add authentication requirements for admin access

### 11. **Security Enhancements - Recommended**
- [ ] Implement CAPTCHA system for bot protection
- [ ] Add input validation enhancement across all endpoints
- [ ] Set up dependency vulnerability scanning
- [ ] Configure error monitoring (Sentry recommended)

## Testing Requirements

### 12. **Pre-Deployment Testing**
- [ ] Run full test suite and ensure all tests pass
- [ ] Test stealth mode premium restrictions work correctly
- [ ] Verify trending/popular dataset features function properly
- [ ] Test mobile responsiveness across all pages
- [ ] Validate payment flows in Stripe test mode
- [ ] Test rate limiting functionality
- [ ] Verify authentication on all protected endpoints
- [ ] **Geographic Filtering Validation**: Run comprehensive geographic filtering tests to ensure BaseHarvester None value handling works correctly across all rollout stages:
  ```bash
  cd testing/geographic-filtering
  ./run_comprehensive_tests.sh
  ```
  - Validate global mode (None values) doesn't cause "NoneType not iterable" errors
  - Confirm UK-only and regional Europe filtering work correctly
  - Verify stage-specific configuration handling
  - Test edge cases and performance caching

### 13. **Cross-Browser Testing**
- [ ] Test theme switching (light/dark/stealth) in major browsers
- [ ] Verify dropdown interactions work properly
- [ ] Test map functionality and dataset visualisation
- [ ] Check responsive design on mobile devices

## Network & Infrastructure

### 14. **Firewall & Network Security**
- [ ] Configure firewall rules (only ports 80, 443 open to public)
- [ ] Set up VPN or bastion host for database access
- [ ] Configure nginx to bind only to necessary interfaces
- [ ] Verify database ports not exposed (confirmed in new architecture)

### 15. **Monitoring Setup**
- [ ] Set up uptime monitoring
- [ ] Configure log rotation and retention
- [ ] Implement health check monitoring
- [ ] Set up security monitoring and alerting

## Documentation & Communication

### 16. **Documentation Updates**
- [ ] Update deployment date in all checklists
- [ ] Document required API keys and their purpose
- [ ] Create admin user guide for analytics dashboard
- [ ] Update README.md with production URLs
- [ ] Document backup and recovery procedures

### 17. **Team Communication**
- [ ] Notify team of deployment schedule
- [ ] Document rollback procedures
- [ ] Set up incident response procedures
- [ ] Assign emergency contacts for production issues

## Post-Deployment Verification

### 18. **Immediate Post-Deploy Checks**
- [ ] Verify all services start successfully
- [ ] Check error logs for any startup issues
- [ ] Test user registration and login flows
- [ ] Verify premium/stealth mode restrictions work
- [ ] Test search functionality and dataset display
- [ ] Check map interactions and theme switching
- [ ] **Post-Deploy Geographic Filtering Check**: Verify geographic filtering still works correctly in production environment:
  ```bash
  # Quick production validation
  docker exec gis_data_platform-api-1 python manage.py test_harvester_configuration --show-config
  
  # Test each rollout stage briefly
  docker exec -e HARVESTER_ROLLOUT_STAGE=global gis_data_platform-api-1 python manage.py test_harvester_configuration
  docker exec -e HARVESTER_ROLLOUT_STAGE=uk_only gis_data_platform-api-1 python manage.py test_harvester_configuration
  ```

### 19. **Performance Verification**
- [ ] Monitor response times and resource usage
- [ ] Check database query performance
- [ ] Verify caching is working (Redis)
- [ ] Test under load if possible

### 20. **Security Verification**
- [ ] Run security headers test
- [ ] Verify SSL certificate is working
- [ ] Test that development features are disabled
- [ ] Confirm no sensitive information is logged
- [ ] Verify rate limiting is active

## Current Feature Status

### Completed Features
- Comprehensive theme system (light/dark/stealth)
- User authentication and premium subscriptions
- Dataset search and discovery
- Interactive map with dataset visualisation  
- Trending and popular dataset algorithms
- British English localisation
- WCAG AA accessibility compliance
- Security hardening (CORS, headers, rate limiting)
- Docker containerisation
- Database models for analytics and OS downloads

### Partially Implemented (Backend Complete)
- **OS Downloads API**: Backend service ready, needs frontend integration
- **Analytics Dashboard**: API endpoints ready, needs admin interface
- **View Tracking**: Working but needs admin visibility

### Pending Implementation
- CAPTCHA bot protection system
- Advanced error monitoring
- Automated dependency scanning
- Full penetration testing

## Recent Fixes Completed (2025-08-26)

### UI/UX Improvements Implemented
- [x] **Time Period Filter Dark Mode**: Fixed text visibility in dark mode for Recent/Historical/All Time buttons
- [x] **Filter Button Styling**: Added proper dark and stealth mode support for all preset filter buttons
- [x] **"All Time" Formatting**: Fixed capitalization from "All time" to "All Time"
- [x] **Filter Scroll Conflict**: Fixed filter panel scrolling interfering with card view by adding proper overflow handling
- [x] **Stealth Mode Audit**: Completed comprehensive audit of all page backgrounds - most already properly implemented

### Preview Window Feature Research
- [x] **Dataset Preview Capability**: Research completed - backend models include `thumbnail_url` and `preview_wms_url` fields
- [x] **Implementation Feasibility**: High - can implement image previews, WMS layer previews, or modal preview windows
- [x] **Recommendations**: 
  - Add hover preview cards with thumbnails
  - Implement modal preview for larger images
  - Use lazy loading for performance
  - Add fallback placeholder for datasets without previews

### 21. **Nginx Rate Limiting - PRODUCTION SETTINGS REQUIRED**
**File**: `gis_data_platform/nginx/nginx.conf`

**CRITICAL**: Current settings optimised for development - must be reverted for production

- [ ] **Lines 34-43**: Revert rate limiting to production values:
  ```nginx
  # CHANGE FROM (Development settings):
  limit_req_zone $binary_remote_addr zone=api:10m rate=300r/m;          # 300 requests/minute
  limit_req_zone $binary_remote_addr zone=search:10m rate=120r/m;       # 120 requests/minute  
  limit_req_zone $binary_remote_addr zone=auth:10m rate=30r/m;          # 30 requests/minute

  # CHANGE TO (Production settings):
  limit_req_zone $binary_remote_addr zone=api:10m rate=60r/m;           # 60 requests/minute
  limit_req_zone $binary_remote_addr zone=search:10m rate=20r/m;        # 20 requests/minute
  limit_req_zone $binary_remote_addr zone=auth:10m rate=10r/m;          # 10 requests/minute
  ```

**Rationale**: Current development settings are too permissive for production:
- General API: 300r/m → 60r/m (5x reduction for security)
- Search API: 120r/m → 20r/m (6x reduction - search is resource-intensive)
- Auth endpoints: 30r/m → 10r/m (3x reduction - prevents brute force attacks)

**Impact if not changed**: Production system vulnerable to:
- API abuse and resource exhaustion
- Brute force authentication attacks
- Search endpoint overload
- Poor performance under attack conditions

## WARNING: Remaining Known Issues

### High Priority Fixes Before Launch
- [ ] **CRITICAL**: Revert nginx rate limiting to production values (item 21)
- [ ] Complete OS Downloads frontend integration (if enabling this feature)
- [ ] Resolve Django admin analytics registration
- [ ] Implement dataset preview window feature (optional for launch)

## Launch Readiness Criteria

**READY TO DEPLOY WHEN:**
- [ ] All critical security items completed (items 1-4)
- [ ] Docker configuration updated for production (items 5-6)  
- [ ] Database properly secured (item 8)
- [ ] All testing completed successfully (items 12-13)
- [ ] Monitoring and documentation in place (items 15-16)
- [ ] Development overrides reverted (item 1)

**OPTIONAL FOR INITIAL LAUNCH:**
- OS Downloads API frontend (can be enabled post-launch)
- Analytics admin interface (can be added post-launch)
- Advanced security features (can be implemented iteratively)

---

## Emergency Contacts & Procedures

### If Issues Occur During Deployment:
1. **Immediate**: Stop deployment and assess impact
2. **Rollback**: Use previous Docker images if critical issues
3. **Monitor**: Check logs and error monitoring
4. **Communicate**: Notify stakeholders of any delays
5. **Document**: Record issues for post-deployment review

### Key Files for Emergency Reference:
- `DEPLOYMENT_SECURITY_CHECKLIST.md` - Security configurations
- `TODO_OS_PREMIUM_DEPLOYMENT.md` - OS API integration status
- `SECURITY_TODO.md` - Security implementation roadmap

---

**WARNING - DEPLOYMENT BLOCKER**: Do not deploy until stealth mode premium restrictions are re-enabled (Item 1)

## Recent Development Progress

**Completed (2025-08-26)**:
- Time Period filter dark mode compatibility
- Filter button styling improvements 
- Stealth mode background audit
- Filter panel scroll behavior fix
- Preview window feasibility research

**Last Updated**: 2025-08-26 (Post UI/UX fixes)
**Next Review**: Before production deployment  
**Responsible**: Development Team Lead