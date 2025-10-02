# Deployment Guide

## Overview

This guide covers deploying the WhatsWhere GIS Platform in various environments, from local development to production. The platform uses Docker containers orchestrated with Docker Compose for consistent deployment across environments.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Environment Setup](#environment-setup)
- [Local Development](#local-development)
- [Staging Deployment](#staging-deployment)
- [Production Deployment](#production-deployment)
- [Database Management](#database-management)
- [SSL/TLS Configuration](#ssltls-configuration)
- [Monitoring and Logging](#monitoring-and-logging)
- [Backup and Recovery](#backup-and-recovery)
- [Performance Tuning](#performance-tuning)
- [Troubleshooting](#troubleshooting)

## Prerequisites

### System Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| CPU | 2 cores | 4+ cores |
| RAM | 4GB | 8GB+ |
| Storage | 20GB | 100GB+ SSD |
| Docker | 20.10+ | Latest |
| Docker Compose | 2.0+ | Latest |

### Software Dependencies

- **Docker Engine**: 20.10 or later
- **Docker Compose**: 2.0 or later
- **Git**: For version control
- **OpenSSL**: For SSL certificate generation

### External Services

- **Stripe Account**: For payment processing
- **Email Service**: SMTP for notifications
- **AI API Keys**: Anthropic, OpenAI, VoyageAI
- **Geocoding Services**: OpenCage API key (optional but recommended)
- **Domain Name**: For production deployment
- **SSL Certificate**: Let's Encrypt or commercial

## Environment Setup

### 1. Clone Repository

```bash
git clone https://github.com/whats-where/gis-platform.git
cd gis-platform/gis_data_platform
```

### 2. Environment Configuration

The platform now uses a centralized `.env` file with automatic environment variable detection. Copy the example file and configure your environment:

```bash
cp .env.example .env
# Edit .env with your specific values
```

#### Main Environment File (`.env`)

```bash
# Django Configuration
DEBUG=False
DJANGO_SECRET_KEY=your_secret_key_here_change_in_production

# Database Configuration
POSTGRES_DB=gis_platform
POSTGRES_USER=postgres
POSTGRES_PASSWORD=secure_postgres_password
DB_NAME=gis_platform
DB_USER=postgres
DB_PASSWORD=secure_postgres_password

# Redis Configuration
REDIS_PASSWORD=secure_redis_password

# Network Configuration
ALLOWED_HOSTS=localhost,127.0.0.1,api,nginx,yourdomain.com
CORS_ALLOWED_ORIGINS=http://localhost:3000,https://yourdomain.com

# Frontend Configuration
FRONTEND_URL=http://localhost:3000

# Stripe Configuration
STRIPE_PUBLISHABLE_KEY=pk_test_your_test_key_here
STRIPE_SECRET_KEY=sk_test_your_test_key_here
STRIPE_WEBHOOK_SECRET=whsec_your_webhook_secret_here
STRIPE_TEST_MODE=true

# Email Configuration
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DEFAULT_FROM_EMAIL=WhatsWhere <noreply@whats-where.com>

# Celery Configuration
CELERY_BROKER_URL=redis://:secure_redis_password@redis:6379/0
CELERY_RESULT_BACKEND=redis://:secure_redis_password@redis:6379/0
```

For component-specific configurations, see the legacy configuration section below.

#### API Environment (`api/.env`)

```bash
# Database Configuration
DATABASE_URL=postgresql://gis_user:secure_password@db:5432/gis_db
DATABASE_HOST=db
DATABASE_NAME=gis_db
DATABASE_USER=gis_user
DATABASE_PASSWORD=secure_password
DATABASE_PORT=5432

# Django Configuration
SECRET_KEY=your-very-long-and-secure-secret-key-here
DEBUG=False
ALLOWED_HOSTS=localhost,127.0.0.1,yourdomainname.com,api.yourdomainname.com
CORS_ALLOWED_ORIGINS=http://localhost:3000,https://yourdomainname.com

# Redis Configuration
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/0

# Email Configuration
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=noreply@whats-where.com
EMAIL_HOST_PASSWORD=your-app-password
DEFAULT_FROM_EMAIL=WhatsWhere <noreply@whats-where.com>

# Stripe Configuration
STRIPE_PUBLISHABLE_KEY=pk_live_your_publishable_key
STRIPE_SECRET_KEY=sk_live_your_secret_key
STRIPE_WEBHOOK_SECRET=whsec_your_webhook_secret

# AI Service Configuration
ANTHROPIC_API_KEY=sk-ant-your-anthropic-key
OPENAI_API_KEY=sk-your-openai-key
VOYAGE_API_KEY=pa-your-voyage-key

# Security
SECURE_SSL_REDIRECT=True
SECURE_PROXY_SSL_HEADER=HTTP_X_FORWARDED_PROTO,https
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True

# Rate Limiting
DEFAULT_THROTTLE_RATES=anon:100/hour,user:1000/hour
```

#### Frontend Environment (`frontend/.env`)

```bash
# API Configuration
REACT_APP_API_URL=http://localhost:8000  # Development
# REACT_APP_API_URL=https://api.yourdomainname.com  # Production
REACT_APP_API_VERSION=v1

# Stripe Configuration
REACT_APP_STRIPE_PUBLISHABLE_KEY=pk_live_your_publishable_key

# Environment
NODE_ENV=production
REACT_APP_ENVIRONMENT=production

# Analytics (optional)
REACT_APP_GOOGLE_ANALYTICS_ID=GA_MEASUREMENT_ID
REACT_APP_SENTRY_DSN=https://your-sentry-dsn

# Feature Flags
REACT_APP_ENABLE_PAYMENT=true
REACT_APP_ENABLE_ANALYTICS=true
REACT_APP_ENABLE_DEBUG_MODE=false

# Build Configuration
GENERATE_SOURCEMAP=false
DISABLE_ESLINT_PLUGIN=true
```

#### Docker Environment (`.env`)

```bash
# Docker Compose Environment
COMPOSE_PROJECT_NAME=gis_platform
COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml

# Network Configuration
EXTERNAL_PORT_HTTP=80
EXTERNAL_PORT_HTTPS=443
EXTERNAL_PORT_API=8000

# Volume Configuration
DB_DATA_PATH=./data/postgres
REDIS_DATA_PATH=./data/redis
NGINX_LOGS_PATH=./logs/nginx
API_LOGS_PATH=./logs/api

# SSL Configuration
SSL_CERT_PATH=./ssl/cert.pem
SSL_KEY_PATH=./ssl/key.pem
```

## Local Development

### Quick Start

The new Docker Compose configuration includes automatic health checks and dependency management:

```bash
# Start all services with health checks
docker-compose up -d

# Watch service health status
docker ps

# View logs with follow
docker-compose logs -f

# Stop services
docker-compose down
```

### Docker Compose Architecture Best Practices

Our Docker Compose setup follows production best practices with environment-specific configurations:

#### File Structure
- **`docker-compose.yml`**: Base configuration with `expose` directives only (no host ports)
- **`docker-compose.dev.yml`**: Development configuration with port mappings for debugging
- **`docker-compose.prod.yml`**: Production configuration with security hardening

#### Key Architectural Improvements
- **Port Separation**: Base file uses `expose` only, dev/prod files add `ports` mappings
- **Service Naming**: Specific database names (`db_platform`, `db_users`, `db_billing`)
- **Network Security**: Database and Redis not exposed to host in base configuration
- **Explicit Configuration**: No automatic overrides - explicit file selection required

### New Features in Development Mode

- **Explicit Development Config**: Use `docker-compose.dev.yml` for development features
- **Automatic Health Checks**: All services have health checks with proper startup dependencies
- **Network Security**: Database and Redis only exposed when using dev configuration
- **Resource Limits**: Built-in resource management prevents system overload

### Development Workflow

```bash
# Start with explicit development configuration
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d

# Wait for services to become healthy (automatic)
echo "Waiting for services to be ready..."
while [ "$(docker ps --filter health=unhealthy --format '{{.Names}}' | wc -l)" -gt 0 ]; do
  sleep 2
done
echo "All services healthy!"

# Run database migrations
docker-compose exec api python manage.py migrate

# Create superuser
docker-compose exec api python manage.py createsuperuser

# Run tests with improved isolation
docker-compose exec api python manage.py test
docker-compose exec frontend npm test

# Access services:
# - Frontend: http://localhost:3000
# - API Direct: http://localhost:8000
# - API via Nginx: http://localhost:3000/api/
# - Platform Database: localhost:5432 (development only)
# - Users Database: localhost:5433 (development only) 
# - Billing Database: localhost:5434 (development only)
# - Redis: localhost:6379 (development only)
```

### Development Configuration

The `docker-compose.dev.yml` file provides development-specific configurations:

```yaml
# docker-compose.dev.yml (explicit development config)
version: '3.8'

services:
  db_platform:
    # Expose database port for development tools
    ports:
      - "5432:5432"

  redis:
    # Expose Redis port for development tools  
    ports:
      - "6379:6379"

  api:
    # Expose API port for direct access during development
    ports:
      - "8000:8000"
    # Enable debug mode for development
    environment:
      DEBUG: "True"
    # Faster health checks for development
    healthcheck:
      interval: 15s
      timeout: 5s
      retries: 2
      start_period: 20s

  frontend:
    # Expose frontend port for direct access
    ports:
      - "3000:3000"
    # Faster health checks for development
    healthcheck:
      interval: 15s
      timeout: 5s
      retries: 2
      start_period: 30s
```

## Staging Deployment

### Staging Configuration

Create `docker-compose.staging.yml`:

```yaml
version: '3.8'

services:
  nginx:
    environment:
      - NGINX_HOST=staging.yourdomain.com
    volumes:
      - ./nginx/staging.conf:/etc/nginx/nginx.conf:ro

  api:
    environment:
      - DEBUG=False
      - ALLOWED_HOSTS=staging.yourdomain.com,api-staging.yourdomain.com
      - STRIPE_PUBLISHABLE_KEY=pk_test_your_test_key
      - STRIPE_SECRET_KEY=sk_test_your_test_key
    deploy:
      resources:
        limits:
          memory: 1G
        reservations:
          memory: 512M

  frontend:
    environment:
      - REACT_APP_API_URL=https://api-staging.yourdomain.com
      - REACT_APP_STRIPE_PUBLISHABLE_KEY=pk_test_your_test_key
    build:
      args:
        - NODE_ENV=production
        - REACT_APP_ENVIRONMENT=staging

  db:
    environment:
      - POSTGRES_DB=gis_staging
    volumes:
      - staging_db_data:/var/lib/postgresql/data

volumes:
  staging_db_data:
```

### Deploy to Staging

```bash
# Deploy to staging with health checks
docker-compose -f docker-compose.yml -f docker-compose.staging.yml up -d

# Wait for all services to be healthy
echo "Waiting for services to be ready..."
while [ "$(docker ps --filter health=unhealthy --format '{{.Names}}' | wc -l)" -gt 0 ]; do
  echo "Waiting for services to become healthy..."
  sleep 10
done
echo "All services are healthy!"

# Run migrations
docker-compose exec api python manage.py migrate

# Collect static files
docker-compose exec api python manage.py collectstatic --noinput

# Run comprehensive health checks
curl -f https://staging.yourdomain.com/api/users/csrf-token/ || echo "API health check failed"
curl -f https://staging.yourdomain.com/ || echo "Frontend health check failed"
```

## Production Deployment

### Production Configuration

The production configuration (`docker-compose.prod.yml`) includes enhanced security, monitoring, and scaling features:

#### Key Production Features:

- **Enhanced Security**: No exposed database/Redis ports, password-protected Redis
- **Health Checks**: Comprehensive health monitoring with proper dependencies  
- **Resource Management**: CPU and memory limits with reservations
- **High Availability**: Multiple replicas with rolling updates
- **SSL/HTTPS**: Full SSL configuration with automatic HTTP→HTTPS redirects
- **Monitoring**: Built-in Watchtower for automated updates
- **Logging**: Centralized logging with rotation

#### Production Docker Compose

The included `docker-compose.prod.yml` provides:

```yaml
version: '3.8'

services:
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/prod.conf:/etc/nginx/nginx.conf:ro
      - ./ssl:/etc/ssl/certs:ro
      - nginx_logs:/var/log/nginx
    depends_on:
      - api
      - frontend
    restart: unless-stopped
    deploy:
      resources:
        limits:
          memory: 256M
        reservations:
          memory: 128M

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      - DEBUG=False
      - ALLOWED_HOSTS=yourdomain.com,api.yourdomain.com
      - SECURE_SSL_REDIRECT=True
    volumes:
      - api_static:/app/static
      - api_media:/app/media
      - api_logs:/app/logs
    restart: unless-stopped
    deploy:
      replicas: 2
      resources:
        limits:
          memory: 2G
        reservations:
          memory: 1G
      update_config:
        parallelism: 1
        delay: 30s
        order: start-first

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
      args:
        - NODE_ENV=production
        - REACT_APP_API_URL=https://api.yourdomain.com
    restart: unless-stopped
    deploy:
      replicas: 2
      resources:
        limits:
          memory: 512M
        reservations:
          memory: 256M

  db:
    image: postgis/postgis:15-3.4
    environment:
      - POSTGRES_DB=gis_production
      - POSTGRES_USER=gis_user
      - POSTGRES_PASSWORD_FILE=/run/secrets/db_password
    volumes:
      - prod_db_data:/var/lib/postgresql/data
      - ./db/init-extensions.sql:/docker-entrypoint-initdb.d/init-extensions.sql:ro
    secrets:
      - db_password
    restart: unless-stopped
    deploy:
      resources:
        limits:
          memory: 4G
        reservations:
          memory: 2G

  redis:
    image: redis:7-alpine
    command: redis-server --appendonly yes --requirepass ${REDIS_PASSWORD}
    volumes:
      - redis_data:/data
    restart: unless-stopped
    deploy:
      resources:
        limits:
          memory: 1G
        reservations:
          memory: 512M

  celery:
    build:
      context: ./api
      dockerfile: Dockerfile
    command: celery -A gis_project worker -l info
    environment:
      - DEBUG=False
      - CELERY_BROKER_URL=redis://:${REDIS_PASSWORD}@redis:6379/0
    depends_on:
      - redis
      - db
    restart: unless-stopped
    deploy:
      replicas: 2
      resources:
        limits:
          memory: 1G
        reservations:
          memory: 512M

  celery-beat:
    build:
      context: ./api
      dockerfile: Dockerfile
    command: celery -A gis_project beat -l info
    environment:
      - DEBUG=False
      - CELERY_BROKER_URL=redis://:${REDIS_PASSWORD}@redis:6379/0
    depends_on:
      - redis
      - db
    restart: unless-stopped
    deploy:
      resources:
        limits:
          memory: 256M

volumes:
  prod_db_data:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /opt/gis_platform/data/postgres
  redis_data:
    driver: local
  api_static:
    driver: local
  api_media:
    driver: local
  api_logs:
    driver: local
  nginx_logs:
    driver: local

secrets:
  db_password:
    file: ./secrets/db_password.txt

networks:
  default:
    name: gis_platform_network
```

### Production Deployment Steps

1. **Prepare Server**

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Create application directory
sudo mkdir -p /opt/gis_platform
sudo chown $USER:$USER /opt/gis_platform
cd /opt/gis_platform
```

2. **Deploy Application**

```bash
# Clone repository
git clone https://github.com/whats-where/gis-platform.git .
cd gis_data_platform

# Create environment-specific configurations
cp .env.example .env.production
# Edit .env.production with production values
ln -s .env.production .env

# Create required directories
mkdir -p nginx/ssl nginx/logs
sudo chown $USER:$USER nginx/ssl nginx/logs

# Deploy with production configuration using deployment script
./scripts/deploy.sh

# Monitor deployment progress
docker-compose logs -f

# Wait for all services to be healthy (automated health checks)
echo "Waiting for all services to be healthy..."
while [ "$(docker ps --filter health=unhealthy --format '{{.Names}}' | wc -l)" -gt 0 ]; do
  echo "Services starting up... ($(docker ps --filter health=starting --format '{{.Names}}' | wc -l) starting, $(docker ps --filter health=unhealthy --format '{{.Names}}' | wc -l) unhealthy)"
  sleep 10
done
echo "All services are healthy!"

# Run initial setup
docker-compose exec api python manage.py migrate
docker-compose exec api python manage.py collectstatic --noinput
docker-compose exec api python manage.py createsuperuser
```

3. **Verify Deployment**

```bash
# Check all services status with health information
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# Verify network architecture
docker network ls | grep gis_data_platform
echo "Backend network (internal): $(docker network inspect gis_data_platform_backend --format '{{.Options.internal}}')"
echo "Frontend network (external): $(docker network inspect gis_data_platform_frontend --format '{{.Options.internal}}')"

# Test security - these should fail (ports not exposed)
echo "Testing database security (should fail):"
nc -zv localhost 5432 || echo "Database properly secured (not accessible from host)"
echo "Testing Redis security (should fail):"
nc -zv localhost 6379 || echo "Redis properly secured (not accessible from host)"

# Test application endpoints
echo "Testing application endpoints:"
curl -f http://localhost:3000/api/users/csrf-token/ && echo "Nginx proxy working"
curl -f http://localhost:8000/api/users/csrf-token/ && echo "Direct API access working (dev mode)"

# Check resource usage
docker stats --no-stream --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}"
```

## Network Architecture

### Security-First Design

The new Docker Compose configuration implements a multi-tier network architecture:

```
┌─────────────────┐    ┌──────────────────┐
│   Public Web    │────│      Nginx       │
│   (Port 80/443) │    │  (Load Balancer) │
└─────────────────┘    └──────────────────┘
                                │
                       ┌────────┴────────┐
                       │  Frontend Net   │ (bridge)
                       │                 │
              ┌────────▼───────┐  ┌──────▼────────┐
              │   Frontend     │  │    Nginx      │
              │ (React/Node)   │  │  (Reverse     │
              │                │  │   Proxy)      │
              └────────────────┘  └───────────────┘
                       │
                ┌──────┴──────────────────┐
                │     Backend Net         │ (internal)
                │                         │
    ┌───────────▼──────┐  ┌───────────────▼──────┐
    │       API        │  │     Database         │
    │   (Django)       │  │   (PostgreSQL)       │
    │                  │  │                      │
    └───────────┬──────┘  └──────────────────────┘
                │
        ┌───────▼───────┐
        │     Redis     │
        │   (Cache)     │
        └───────────────┘
```

### Network Security Features

- **Frontend Network**: Public-facing components (Nginx, Frontend)
- **Backend Network**: Internal-only (API, Database, Redis) with `internal: true`
- **No Direct Database Access**: Database and Redis ports not exposed to host
- **Service-to-Service Communication**: All inter-service communication over Docker networks
- **Health-Check Dependencies**: Services start only after dependencies are healthy

### Network Commands

```bash
# List networks
docker network ls | grep gis_data_platform

# Inspect network configuration
docker network inspect gis_data_platform_frontend
docker network inspect gis_data_platform_backend

# Check which containers are on which networks
docker ps --format "table {{.Names}}" | xargs -I {} sh -c 'echo "Container: {}" && docker inspect {} --format "{{range .NetworkSettings.Networks}}{{.NetworkMode}} {{end}}"'
```

## Deployment Scripts and Automation

### Production Deployment Script

Create a deployment script for easy production deployments:

```bash
#!/bin/bash
# scripts/deploy.sh - Production deployment script

set -e  # Exit on any error

echo "🚀 Starting production deployment..."

# Set environment
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml

# Pull latest images
echo "📦 Pulling latest images..."
docker-compose pull

# Deploy with zero-downtime restart
echo "🔄 Deploying services..."
docker-compose up -d --remove-orphans

# Wait for health checks
echo "🏥 Waiting for health checks..."
timeout 300 bash -c '
  while [ "$(docker ps --filter health=unhealthy --format "{{.Names}}" | wc -l)" -gt 0 ]; do
    echo "Waiting for services to be healthy..."
    sleep 5
  done
'

# Run migrations
echo "📊 Running database migrations..."
docker-compose exec -T api python manage.py migrate --no-input

# Collect static files
echo "📁 Collecting static files..."
docker-compose exec -T api python manage.py collectstatic --no-input

echo "✅ Deployment completed successfully!"

# Show status
docker-compose ps
```

### Environment-Specific Configuration

#### Development Environment

```bash
# .env.development
DEBUG=True
DJANGO_SECRET_KEY=dev-secret-key-not-for-production
DATABASE_URL=postgresql://postgres:postgres@db_platform:5432/gis_platform
STRIPE_TEST_MODE=true
```

#### Production Environment

```bash
# .env.production  
DEBUG=False
DJANGO_SECRET_KEY=${SECRET_KEY}
DATABASE_URL=${DATABASE_URL}
STRIPE_TEST_MODE=false
ALLOWED_HOSTS=${DOMAIN_NAME}
```

#### Environment Template

```bash
# .env.example
DEBUG=False
DJANGO_SECRET_KEY=change-me-in-production
DATABASE_URL=postgresql://user:password@host:5432/dbname
STRIPE_PUBLISHABLE_KEY=pk_test_your_key_here
STRIPE_SECRET_KEY=sk_test_your_key_here
```

### Orchestration Recommendations

#### For Large-Scale Production

Consider these orchestration platforms for scaling:

**Docker Swarm (Simpler)**
```bash
# Initialize swarm
docker swarm init

# Deploy stack
docker stack deploy -c docker-compose.yml -c docker-compose.prod.yml gis-platform

# Scale services
docker service scale gis-platform_api=3
```

**Kubernetes (Advanced)**
```bash
# Convert docker-compose to Kubernetes manifests
kompose convert -f docker-compose.yml -f docker-compose.prod.yml

# Deploy to cluster
kubectl apply -f ./k8s/

# Scale deployment
kubectl scale deployment api --replicas=3
```

#### Benefits of Container Orchestration

- **Automatic Scaling**: Scale services based on CPU/memory usage
- **Health Monitoring**: Automatic restart of failed containers
- **Rolling Updates**: Zero-downtime deployments
- **Load Balancing**: Built-in load distribution
- **Secret Management**: Secure handling of sensitive data
- **Service Discovery**: Automatic service registration and discovery

#### Recommended Infrastructure

1. **Small to Medium (< 1000 users)**: Docker Compose with deploy script
2. **Medium (1000-10000 users)**: Docker Swarm with multiple nodes  
3. **Large (> 10000 users)**: Kubernetes (EKS/GKE/AKS) with managed services

## Database Management

### Backup

```bash
#!/bin/bash
# backup.sh

BACKUP_DIR="/opt/backups/gis_platform"
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/db_backup_$DATE.sql"

# Create backup directory
mkdir -p $BACKUP_DIR

# Backup database
docker-compose exec -T db pg_dump -U gis_user gis_production > $BACKUP_FILE

# Compress backup
gzip $BACKUP_FILE

# Keep only last 30 days of backups
find $BACKUP_DIR -name "*.sql.gz" -mtime +30 -delete

echo "Backup completed: $BACKUP_FILE.gz"
```

### Restore

```bash
#!/bin/bash
# restore.sh

BACKUP_FILE=$1

if [ -z "$BACKUP_FILE" ]; then
    echo "Usage: $0 <backup_file.sql.gz>"
    exit 1
fi

# Extract backup
gunzip -c $BACKUP_FILE > /tmp/restore.sql

# Stop services
docker-compose stop api celery celery-beat

# Drop and recreate database
docker-compose exec db dropdb -U gis_user gis_production
docker-compose exec db createdb -U gis_user gis_production

# Restore backup
docker-compose exec -T db psql -U gis_user gis_production < /tmp/restore.sql

# Start services
docker-compose start api celery celery-beat

# Clean up
rm /tmp/restore.sql

echo "Database restored from $BACKUP_FILE"
```

### Automated Backups

Add to crontab:

```bash
# Daily backups at 2 AM
0 2 * * * /opt/gis_platform/scripts/backup.sh

# Weekly database maintenance
0 3 * * 0 docker-compose exec db vacuumdb -U gis_user -z gis_production
```

## SSL/TLS Configuration

### Let's Encrypt Setup

```bash
# Install Certbot
sudo apt install certbot

# Generate certificates
sudo certbot certonly --standalone \
  -d yourdomain.com \
  -d api.yourdomain.com \
  --email admin@whats-where.com \
  --agree-tos

# Copy certificates
sudo cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem ./ssl/cert.pem
sudo cp /etc/letsencrypt/live/yourdomain.com/privkey.pem ./ssl/key.pem

# Set permissions
sudo chown $USER:$USER ./ssl/*.pem
chmod 600 ./ssl/*.pem
```

### Nginx SSL Configuration

Create `nginx/prod.conf`:

```nginx
upstream api_backend {
    server api:8000;
}

upstream frontend_backend {
    server frontend:3000;
}

# HTTP to HTTPS redirect
server {
    listen 80;
    server_name yourdomain.com api.yourdomain.com;
    return 301 https://$server_name$request_uri;
}

# Main application
server {
    listen 443 ssl http2;
    server_name yourdomain.com;

    ssl_certificate /etc/ssl/certs/cert.pem;
    ssl_certificate_key /etc/ssl/certs/key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES128-GCM-SHA256:ECDHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;

    # Security headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Frame-Options DENY always;
    add_header X-Content-Type-Options nosniff always;
    add_header X-XSS-Protection "1; mode=block" always;

    # Rate limiting
    limit_req_zone $binary_remote_addr zone=main:10m rate=10r/s;
    limit_req zone=main burst=20 nodelay;

    location / {
        proxy_pass http://frontend_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

# API server
server {
    listen 443 ssl http2;
    server_name api.yourdomain.com;

    ssl_certificate /etc/ssl/certs/cert.pem;
    ssl_certificate_key /etc/ssl/certs/key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    # API rate limiting
    limit_req_zone $binary_remote_addr zone=api:10m rate=30r/s;
    limit_req zone=api burst=60 nodelay;

    location / {
        proxy_pass http://api_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # CORS headers
        add_header Access-Control-Allow-Origin https://yourdomain.com;
        add_header Access-Control-Allow-Methods "GET, POST, PUT, DELETE, OPTIONS";
        add_header Access-Control-Allow-Headers "Authorization, Content-Type";
    }

    # Static files
    location /static/ {
        alias /var/www/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    location /media/ {
        alias /var/www/media/;
        expires 1d;
    }
}
```

### Certificate Renewal

```bash
# Create renewal script
cat > /opt/gis_platform/scripts/renew_ssl.sh << 'EOF'
#!/bin/bash

# Renew certificates
sudo certbot renew --quiet

# Copy to application directory
sudo cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem /opt/gis_platform/ssl/cert.pem
sudo cp /etc/letsencrypt/live/yourdomain.com/privkey.pem /opt/gis_platform/ssl/key.pem

# Fix permissions
sudo chown gis_user:gis_user /opt/gis_platform/ssl/*.pem
chmod 600 /opt/gis_platform/ssl/*.pem

# Reload nginx
docker-compose exec nginx nginx -s reload

echo "SSL certificates renewed"
EOF

chmod +x /opt/gis_platform/scripts/renew_ssl.sh

# Add to crontab for automatic renewal
echo "0 3 1 * * /opt/gis_platform/scripts/renew_ssl.sh" | crontab -
```

## Monitoring and Logging

### Health Checks

Create health check endpoints:

```python
# api/health/views.py
from django.http import JsonResponse
from django.db import connection
from django.core.cache import cache
import redis

def health_check(request):
    """Basic health check endpoint"""
    try:
        # Database check
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        
        # Redis check
        cache.set('health_check', 'ok', 10)
        cache_value = cache.get('health_check')
        
        return JsonResponse({
            'status': 'healthy',
            'database': 'ok',
            'cache': 'ok' if cache_value == 'ok' else 'error',
            'timestamp': timezone.now().isoformat()
        })
    except Exception as e:
        return JsonResponse({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': timezone.now().isoformat()
        }, status=503)
```

### Logging Configuration

Update `settings.py`:

```python
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'json': {
            'format': '{"level": "%(levelname)s", "time": "%(asctime)s", "module": "%(module)s", "message": "%(message)s"}',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': '/app/logs/django.log',
            'maxBytes': 1024*1024*50,  # 50 MB
            'backupCount': 5,
            'formatter': 'json',
        },
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console', 'file'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
        'datasets': {
            'handlers': ['console', 'file'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}
```

### Monitoring Script

```bash
#!/bin/bash
# monitor.sh

LOG_FILE="/opt/gis_platform/logs/monitoring.log"
ALERT_EMAIL="admin@whats-where.com"

check_service() {
    local service=$1
    local url=$2
    
    if curl -f -s "$url" > /dev/null; then
        echo "$(date): $service - OK" >> $LOG_FILE
    else
        echo "$(date): $service - FAILED" >> $LOG_FILE
        echo "Service $service is down!" | mail -s "Service Alert" $ALERT_EMAIL
    fi
}

# Check services
check_service "Frontend" "https://yourdomain.com"
check_service "API" "https://api.yourdomain.com/api/health/"

# Check disk space
DISK_USAGE=$(df / | tail -1 | awk '{print $5}' | sed 's/%//')
if [ $DISK_USAGE -gt 80 ]; then
    echo "$(date): Disk usage is ${DISK_USAGE}%" >> $LOG_FILE
    echo "High disk usage: ${DISK_USAGE}%" | mail -s "Disk Alert" $ALERT_EMAIL
fi

# Check container health
UNHEALTHY=$(docker ps --filter "health=unhealthy" -q | wc -l)
if [ $UNHEALTHY -gt 0 ]; then
    echo "$(date): $UNHEALTHY unhealthy containers" >> $LOG_FILE
    docker ps --filter "health=unhealthy" | mail -s "Container Health Alert" $ALERT_EMAIL
fi
```

Add to crontab:
```bash
# Monitor every 5 minutes
*/5 * * * * /opt/gis_platform/scripts/monitor.sh
```

## Performance Tuning

### Database Optimization

```sql
-- Add indexes for common queries
CREATE INDEX CONCURRENTLY idx_datasets_data_type ON datasets_dataset(data_type);
CREATE INDEX CONCURRENTLY idx_datasets_source ON datasets_dataset(source);
CREATE INDEX CONCURRENTLY idx_datasets_licensing ON datasets_dataset(licensing);
CREATE INDEX CONCURRENTLY idx_datasets_quality ON datasets_dataset(quality_score);
CREATE INDEX CONCURRENTLY idx_datasets_updated ON datasets_dataset(last_updated);

-- Spatial indexes
CREATE INDEX CONCURRENTLY idx_datasets_bbox_gist ON datasets_dataset USING GIST(bbox);

-- Text search indexes
CREATE INDEX CONCURRENTLY idx_datasets_search_vector ON datasets_dataset USING GIN(search_vector);

-- Analyze tables
ANALYZE datasets_dataset;
ANALYZE users_user;
ANALYZE billing_subscription;
```

### Redis Configuration

```conf
# redis.conf
maxmemory 1gb
maxmemory-policy allkeys-lru
save 900 1
save 300 10
save 60 10000
appendonly yes
appendfsync everysec
```

### Application Performance

```python
# settings.py performance settings

# Database connection pooling
DATABASES = {
    'default': {
        'ENGINE': 'django.contrib.gis.db.backends.postgis',
        'NAME': os.getenv('DATABASE_NAME'),
        'USER': os.getenv('DATABASE_USER'),
        'PASSWORD': os.getenv('DATABASE_PASSWORD'),
        'HOST': os.getenv('DATABASE_HOST'),
        'PORT': os.getenv('DATABASE_PORT'),
        'CONN_MAX_AGE': 600,
        'OPTIONS': {
            'MAX_CONNS': 20,
            'ATOMIC_REQUESTS': True,
        }
    }
}

# Cache configuration
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': os.getenv('REDIS_URL'),
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'CONNECTION_POOL_KWARGS': {
                'max_connections': 50,
                'retry_on_timeout': True,
            }
        },
        'KEY_PREFIX': 'gis_platform',
        'TIMEOUT': 300,
    }
}

# Session configuration
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'default'

# Static files compression
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Gunicorn configuration for production
GUNICORN_WORKERS = multiprocessing.cpu_count() * 2 + 1
GUNICORN_WORKER_CLASS = 'gevent'
GUNICORN_WORKER_CONNECTIONS = 1000
```

## Troubleshooting

### Common Issues

#### 1. Database Connection Errors

```bash
# Check database status
docker-compose exec db pg_isready -U gis_user

# Check database logs
docker-compose logs db

# Test connection manually
docker-compose exec db psql -U gis_user -d gis_db -c "SELECT version();"

# Reset database if corrupted
docker-compose stop api celery
docker-compose exec db dropdb -U gis_user gis_db
docker-compose exec db createdb -U gis_user gis_db
docker-compose exec api python manage.py migrate
```

#### 2. SSL Certificate Issues

```bash
# Check certificate validity
openssl x509 -in ssl/cert.pem -text -noout

# Test SSL connection
openssl s_client -connect yourdomain.com:443 -servername yourdomain.com

# Regenerate certificates
sudo certbot delete --cert-name yourdomain.com
sudo certbot certonly --standalone -d yourdomain.com -d api.yourdomain.com
```

#### 3. Performance Issues

```bash
# Check resource usage
docker stats

# Analyze slow queries
docker-compose exec db psql -U gis_user -d gis_db -c "
SELECT query, mean_time, calls 
FROM pg_stat_statements 
ORDER BY mean_time DESC 
LIMIT 10;"

# Check Redis memory usage
docker-compose exec redis redis-cli info memory

# Monitor API response times
curl -w "@curl-format.txt" -o /dev/null -s "https://api.yourdomain.com/api/datasets/search/"
```

#### 4. Frontend Build Issues

```bash
# Check build logs
docker-compose logs frontend

# Rebuild frontend
docker-compose build --no-cache frontend

# Check for JavaScript errors
docker-compose exec frontend npm run build

# Test frontend locally
cd frontend
npm install
npm start
```

### Debug Mode

Enable debug mode for troubleshooting:

```bash
# Temporary debug mode
docker-compose exec api python manage.py shell
>>> from django.conf import settings
>>> settings.DEBUG = True

# Or restart with debug environment
docker-compose down
export DEBUG=True
docker-compose up -d api
```

### Log Analysis

```bash
# Real-time log monitoring
docker-compose logs -f api | grep ERROR

# Extract errors from last 24 hours
docker-compose logs --since 24h api | grep ERROR > /tmp/api_errors.log

# Analyze Nginx access logs
docker-compose exec nginx tail -f /var/log/nginx/access.log | awk '$9 >= 400'

# Database query analysis
docker-compose exec db psql -U gis_user -d gis_db -c "
SELECT schemaname, tablename, attname, n_distinct, correlation 
FROM pg_stats 
WHERE tablename = 'datasets_dataset';"
```

## Security Checklist

- [ ] All default passwords changed
- [ ] SSL/TLS certificates properly configured
- [ ] Firewall rules configured (only 80, 443, 22 open)
- [ ] Database access restricted to application containers only
- [ ] API rate limiting enabled
- [ ] Security headers configured in Nginx
- [ ] Regular security updates applied
- [ ] Backup encryption enabled
- [ ] Access logs monitored
- [ ] Failed login attempts monitored

## Maintenance Schedule

### Daily
- Monitor system health
- Check error logs
- Verify backups completed

### Weekly
- Review security logs
- Update SSL certificates if needed
- Cleanup old log files
- Database maintenance (VACUUM, ANALYZE)

### Monthly
- Security updates
- Performance review
- Backup restoration test
- SSL certificate renewal check

### Quarterly
- Full system backup
- Disaster recovery test
- Performance optimization review
- Security audit

This deployment guide provides comprehensive coverage for deploying the WhatsWhere GIS Platform in production environments with proper security, monitoring, and maintenance procedures.