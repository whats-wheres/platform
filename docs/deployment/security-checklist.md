# Production Deployment Security Checklist

## Critical Pre-Deployment Tasks

### Phase 1 - Secrets and Credentials (COMPLETED)
- [x] **Django Secret Key**: Moved to environment variable, generate new 50-character key for production
- [x] **Database Credentials**: Strong passwords implemented, moved to environment variables
- [x] **Debug Mode**: Disabled by default (DEBUG=False)
- [x] **Environment Configuration**: .env.example created with secure defaults

### Phase 2 - Security Hardening (COMPLETED)  
- [x] **CORS Configuration**: Restricted to specific domains, removed wildcard access
- [x] **Security Headers**: Comprehensive headers implemented including CSP, XSS protection
- [x] **Rate Limiting**: Tiered approach with strict limits on auth endpoints
- [x] **Authentication**: Verified all endpoints have appropriate permission classes

## Before Going Live - MANDATORY STEPS

### 1. Environment Setup
```bash
# Copy and customize environment file
cp .env.example .env

# Generate secure Django secret key
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# Update .env with:
# - Generated secret key
# - Strong database passwords (16+ chars with symbols)
# - Your actual domain names
# - Remove localhost from ALLOWED_HOSTS and CORS_ALLOWED_ORIGINS
```

### 2. Database Security
- [ ] Change default database credentials to strong passwords
- [ ] Remove 'postgres' user access, create dedicated app user
- [ ] Set up database backups with encryption
- [ ] Configure PostgreSQL to only accept connections from app containers

### 3. Domain and HTTPS Setup  
- [ ] Update ALLOWED_HOSTS to only include your production domains
- [ ] Update CORS_ALLOWED_ORIGINS to only include your HTTPS frontend URLs
- [ ] Enable HTTPS redirect in nginx
- [ ] Uncomment HSTS header in nginx.conf after HTTPS is working
- [ ] Set up SSL certificates (Let's Encrypt recommended)

### 4. Container Security
```bash
# Remove development volumes in docker-compose.yml
# Comment out these lines for production:
# volumes:
#   - ./api:/app
#   - ./frontend:/app
#   - /app/node_modules
```

### 5. Network Security
- [ ] Set up firewall rules (only ports 80, 443 open to public)
- [ ] Configure nginx to only bind to necessary interfaces
- [ ] Remove database port exposure (5432) from docker-compose.yml in production
- [ ] Set up VPN or bastion host for database access

### 6. Monitoring and Logging
- [ ] Set up error monitoring (Sentry recommended)
- [ ] Configure log rotation and retention
- [ ] Set up security monitoring and alerting
- [ ] Implement health checks and uptime monitoring

## Security Configuration Reference

### Required Environment Variables
```env
DJANGO_SECRET_KEY=your-50-character-secret-key
DEBUG=False
POSTGRES_PASSWORD=your-secure-database-password
ALLOWED_HOSTS=yourdomain.com
CORS_ALLOWED_ORIGINS=https://yourdomain.com

# Geocoding Security
OPENCAGE_API_KEY=your-opencage-api-key-here
GEOCODING_PROVIDERS=opencage,nominatim
GEOCODING_CACHE_TTL_DAYS=30
GEOCODING_REQUEST_TIMEOUT=10

# Additional Security Keys
STRIPE_PUBLISHABLE_KEY=pk_live_your-stripe-key
STRIPE_SECRET_KEY=sk_live_your-stripe-secret
ANTHROPIC_API_KEY=sk-ant-your-anthropic-key
```

### Production Docker Compose Changes
```yaml
# Remove development configurations:
# - Volume mounts for hot reloading  
# - DEBUG=True environment variables
# - Exposed database ports
# - Development-only environment variables

# Add production configurations:
# - Restart policies
# - Resource limits
# - Health checks
```

### Nginx Production Configuration
```nginx
# Enable HTTPS redirect:
server {
    listen 80;
    server_name yourdomain.com;
    return 301 https://$server_name$request_uri;
}

# Enable HSTS after HTTPS is working:
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;
```

## Post-Deployment Verification

### Security Headers Check
Use [Security Headers](https://securityheaders.com/) to verify your site gets an A rating.

### SSL Configuration Check  
Use [SSL Labs](https://www.ssllabs.com/ssltest/) to verify SSL configuration gets an A rating.

### Application Security Testing
- [ ] Run dependency vulnerability scan: `npm audit` and `safety check`
- [ ] Test rate limiting with multiple requests
- [ ] Verify authentication is required for protected endpoints
- [ ] Test CORS restrictions with different origins

### Penetration Testing Checklist
- [ ] SQL injection testing
- [ ] XSS vulnerability scanning
- [ ] Authentication bypass attempts
- [ ] Rate limiting verification
- [ ] Error message information disclosure testing

## Incident Response Plan

### If Security Breach Detected:
1. **Immediate**: Isolate affected systems
2. **Rotate**: All passwords and API keys
3. **Patch**: Any identified vulnerabilities
4. **Monitor**: Enhanced logging and monitoring
5. **Document**: Incident for future prevention

### Emergency Contacts:
- Technical Lead: [Your Contact]
- Security Team: [Your Security Contact]  
- Hosting Provider: [Provider Support]

---
**WARNING**: This application is NOT production-ready until all checklist items are completed. Do not deploy with default credentials or debug mode enabled.

**Last Updated**: [Update this date when checklist is modified]