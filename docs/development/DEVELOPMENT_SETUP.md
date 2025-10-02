# Development Setup Guide

This guide covers the setup process for the GIS Data Platform development environment with multi-database architecture.

## Prerequisites

- Docker and Docker Compose
- PostgreSQL client tools (psql, pg_isready)
- Node.js 18+ (for frontend development)
- Python 3.11+ (for local API development)

## Quick Start

1. **Clone and Navigate**
   ```bash
   git clone <repository-url>
   cd gis_data_platform
   ```

2. **Environment Configuration**
   ```bash
   cp .env.example .env.development
   # Edit .env.development with your specific configuration
   ```

3. **Database Setup**
   ```bash
   # Automated setup (recommended) - sets up databases without migrations
   ./scripts/setup_databases.sh
   
   # With verbose output
   ./scripts/setup_databases.sh --verbose
   
   # Force clean rebuild (WARNING: destroys all data)
   ./scripts/setup_databases.sh --force
   
   # Or manual setup
   docker-compose up -d db_platform db_users db_billing
   ./scripts/test_db_connections.sh --verbose
   ```

4. **Start All Services**
   ```bash
   docker-compose up -d
   ```

## Database Architecture

The platform uses a multi-database architecture for security, performance, and compliance:

### Required Services (Platform + Redis)

These services are mandatory for the platform to function and must be available at startup:

| Service | Port | Purpose | Features |
|---------|------|---------|----------|
| **Platform DB** | 5432 | Main GIS data, datasets, search | PostGIS, pgvector extensions |
| **Redis** | 6379 | Caching, session storage, task queue | In-memory data structure store |

The API service **blocks startup** until these services are healthy and ready.

### Optional Services (Users, Billing)

These databases provide extended functionality but are **not required for startup**:

| Database | Port | Purpose | Special Features | Startup Behavior |
|----------|------|---------|------------------|-------------------|
| **Users** | 5433 | Authentication, user profiles, PII | Encryption-ready, audit logging | Optional - API starts without it |
| **Billing** | 5434 | Subscriptions, payments, financial data | PCI-DSS considerations, isolated access | Optional - API starts without it |

**Resilient Startup Design**: The API service in `docker-compose.yml` depends only on `db_platform` and `redis` health checks. Users and Billing database dependencies have been intentionally removed to enable graceful degradation.

**Benefits of Optional Service Design:**
- **Graceful Degradation**: Core GIS functionality remains available even if authentication or billing services fail
- **Independent Deployment**: Each database can be updated or maintained independently  
- **Development Flexibility**: Developers can work on core features without all services running
- **Resilient Startup**: API won't be blocked by temporary failures in non-critical database services

**Important**: Features requiring Users/Billing databases should handle connection failures gracefully and provide appropriate fallbacks. See the [Optional Database Handling](#optional-database-handling) section for implementation guidance.

### Bootstrapping & Init Scripts

Database containers run initialization scripts automatically during first startup:

**Script Locations:**
- Platform DB: `./docker/db/platform/init/20-bootstrap-tables.sql`
- Users DB: `./docker/db/users/init/20-bootstrap-tables.sql`  
- Billing DB: `./docker/db/billing/init/20-bootstrap-tables.sql`

**Entrypoint Behavior:**
- Scripts in `/docker-entrypoint-initdb.d/` run automatically on container creation
- Entrypoint script (`./docker/db/platform/docker-entrypoint-initdb.d/init.sh`) orchestrates the initialization
- Bootstrap tables are created before Django migrations run

**Bootstrap Table Contents:**
- **Platform Database**: Dataset management, spatial data, search indexes, and view analytics
- **Users Database**: User profiles, API usage tracking, PII data (encrypted), security logs, and session management
- **Billing Database**: Stripe integration, subscription management, payment methods, invoices, and usage tracking

**Environment Controls:**
- `ENABLE_BOOTSTRAP_TABLES=true/false` - Controls whether bootstrap tables are created
- `INIT_BOOTSTRAP=true/false` - Alternative flag for conditional initialization
- See [Bootstrap Table Configuration](#bootstrap-table-configuration) for safer alternatives to manual file removal

**Important**: Initialization scripts only run during **first container creation**. To apply init script changes:
```bash
# Recreate database volumes (destroys data)
./scripts/setup_databases.sh --force
# OR
docker-compose down -v && docker-compose up -d
```

### Optional PostGIS Extensions

PostGIS Tiger geocoder and address standardizer extensions can be enabled by setting `ENABLE_POSTGIS_TIGER_GEOCODER=true` in your environment configuration. These extensions provide enhanced US address geocoding capabilities but require specific PostGIS base image support:

- **Required Extensions**: `fuzzystrmatch`, `address_standardizer`, `address_standardizer_data_us`, `postgis_tiger_geocoder`
- **Base Image Requirements**: Use PostGIS images with full extension support (e.g., `postgis/postgis:15-3.3`)
- **Availability Check**: Extensions are only created if available in the base image to prevent initialization failures

If these extensions are not available in your PostGIS installation, the platform will function normally without US-specific geocoding features.

### Testing Database Connections

Verify database connectivity using the provided testing utilities:

**Automated Connection Tests:**
```bash
# Test all databases with verbose output
./scripts/test_db_connections.sh --verbose

# Test using localhost ports (for external tools)
./scripts/test_db_connections.sh --verbose --localhost

# Test specific database only
./scripts/test_db_connections.sh --database platform
```

**Manual Connection Verification:**
```bash
# Check service status
docker-compose ps

# Test database readiness
./scripts/wait-for-db.sh --verbose

# Direct database connections
docker-compose exec db_platform psql -U postgres -d gis_platform -c "SELECT version();"
docker-compose exec db_users psql -U postgres -d gis_users -c "SELECT current_database();"
docker-compose exec db_billing psql -U postgres -d gis_billing -c "SELECT current_database();"
```

**Database Routing Verification:**
```bash
# Check Django database routing configuration
docker-compose exec api python manage.py shell -c "
from django.db import connections
print('Available databases:', list(connections.databases.keys()))
"
```

**Related Files:**
- Database router implementation: [`api/core/db_routers.py`](api/core/db_routers.py)
- Connection testing script: [`scripts/test_db_connections.sh`](scripts/test_db_connections.sh)
- Database wait helper: [`scripts/wait-for-db.sh`](scripts/wait-for-db.sh)
- Docker Compose configuration: [`docker-compose.yml`](docker-compose.yml)

### Database Users

Each database has two user types:
- **Superuser** (`postgres`): Database administration, migrations, schema changes
- **Application User** (`gis_*_app`): Limited privileges for application operations only

### Connection Details

**Platform Database:**
- Host: localhost:5432
- Database: gis_platform  
- Superuser: postgres / dev_platform_password
- App User: gis_platform_app / dev_platform_app_password

**Users Database:**
- Host: localhost:5433
- Database: gis_users
- Superuser: postgres / dev_users_password  
- App User: gis_users_app / dev_users_app_password

**Billing Database:**
- Host: localhost:5434
- Database: gis_billing
- Superuser: postgres / dev_billing_password
- App User: gis_billing_app / dev_billing_app_password

## Optional Database Handling

This section provides guidance for handling optional database failures gracefully, ensuring the platform remains functional when Users or Billing databases are unavailable.

### Feature Flags and Environment Variables

Use environment variables to toggle features based on database availability:

```python
# settings.py
FEATURES = {
    'user_authentication': os.getenv('ENABLE_USER_AUTH', 'true').lower() == 'true',
    'billing_system': os.getenv('ENABLE_BILLING', 'true').lower() == 'true',
    'user_profiles': os.getenv('ENABLE_USER_PROFILES', 'true').lower() == 'true',
}

# Check database availability at startup
DATABASE_HEALTH = {
    'users_db_available': False,
    'billing_db_available': False,
}
```

### Database Access with Graceful Fallbacks

Wrap database operations in try/except blocks with appropriate fallbacks:

```python
from django.db import OperationalError
from django.conf import settings

def get_user_profile(user_id):
    """
    Retrieve user profile with graceful fallback for database unavailability.
    """
    if not settings.FEATURES.get('user_profiles', False):
        return None
        
    try:
        from api.users.models import UserProfile
        return UserProfile.objects.using('users').get(user_id=user_id)
    except OperationalError as e:
        # Users database unavailable
        logger.warning(f"Users database unavailable: {e}")
        return None
    except UserProfile.DoesNotExist:
        return None

def create_billing_record(user_id, amount):
    """
    Create billing record with fallback to logging when database unavailable.
    """
    if not settings.FEATURES.get('billing_system', False):
        logger.info(f"Billing disabled - would bill user {user_id}: ${amount}")
        return None
        
    try:
        from api.billing.models import BillingRecord
        return BillingRecord.objects.using('billing').create(
            user_id=user_id, 
            amount=amount
        )
    except OperationalError as e:
        # Billing database unavailable - log for later processing
        logger.error(f"Billing database unavailable, logging transaction: user={user_id}, amount=${amount}, error={e}")
        # Could queue for retry, send to external service, etc.
        return None
```

### Centralised Database Helper Wrapper

Create a database routing helper for consistent handling:

```python
# api/core/db_helpers.py
from django.db import connections, OperationalError
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

class DatabaseHelper:
    """Centralised helper for database operations with fallback handling."""
    
    @staticmethod
    def is_database_available(database_alias):
        """Check if a database connection is available."""
        try:
            conn = connections[database_alias]
            conn.ensure_connection()
            return True
        except (OperationalError, KeyError):
            return False
    
    @staticmethod
    def safe_database_operation(database_alias, operation, fallback=None, log_errors=True):
        """
        Execute database operation with automatic fallback handling.
        
        Args:
            database_alias: Database connection name ('users', 'billing', etc.)
            operation: Callable that performs the database operation
            fallback: Value to return if operation fails
            log_errors: Whether to log connection errors
            
        Returns:
            Operation result or fallback value
        """
        try:
            return operation()
        except OperationalError as e:
            if log_errors:
                logger.warning(f"Database '{database_alias}' unavailable: {e}")
            return fallback

# Usage example:
def get_user_billing_status(user_id):
    def billing_query():
        from api.billing.models import Subscription
        return Subscription.objects.using('billing').filter(user_id=user_id).first()
    
    return DatabaseHelper.safe_database_operation(
        database_alias='billing',
        operation=billing_query,
        fallback={'status': 'unknown', 'message': 'Billing service temporarily unavailable'}
    )
```

### Health Checks and Monitoring

Differentiate between liveness and readiness probes:

```python
# api/core/health.py
from django.http import JsonResponse
from django.db import connections, OperationalError

def health_check(request):
    """
    Liveness probe: API is running and core functionality is available.
    Only checks required services (Platform DB + Redis).
    """
    try:
        # Check platform database (required)
        platform_conn = connections['default']
        platform_conn.ensure_connection()
        
        # Check Redis if configured
        # redis_client.ping()
        
        return JsonResponse({'status': 'healthy', 'service': 'gis-platform-api'})
    except Exception as e:
        return JsonResponse({'status': 'unhealthy', 'error': str(e)}, status=503)

def readiness_check(request):
    """
    Readiness probe: All services status including optional databases.
    Returns degraded status if optional services are unavailable.
    """
    status = {'status': 'ready', 'services': {}}
    overall_ready = True
    
    # Check required services
    for db_name, required in [('default', True), ('users', False), ('billing', False)]:
        try:
            conn = connections[db_name]
            conn.ensure_connection()
            status['services'][db_name] = 'available'
        except Exception as e:
            status['services'][db_name] = f'unavailable: {str(e)}'
            if required:
                overall_ready = False
    
    if not overall_ready:
        status['status'] = 'not_ready'
        return JsonResponse(status, status=503)
    elif any('unavailable' in s for s in status['services'].values()):
        status['status'] = 'degraded'  # Optional services down but core functional
    
    return JsonResponse(status)
```

### User Messaging for Degraded Service

Provide clear messages when features are unavailable:

```python
# In views or templates
def dashboard_view(request):
    context = {
        'user_profiles_available': DatabaseHelper.is_database_available('users'),
        'billing_available': DatabaseHelper.is_database_available('billing'),
    }
    
    if not context['user_profiles_available']:
        messages.warning(request, 'User profile features are temporarily unavailable.')
    
    if not context['billing_available']:
        messages.info(request, 'Billing information is temporarily unavailable.')
    
    return render(request, 'dashboard.html', context)
```

This approach ensures the platform remains functional even when optional databases are unavailable, providing a graceful degradation of service rather than complete failure.

## Bootstrap Table Configuration

Instead of manually removing bootstrap SQL files, use safer environment-based approaches to control initialization:

### Environment Flag Control

Control bootstrap table creation using environment variables:

**Option 1: Global Bootstrap Control**
```bash
# .env.development or .env.production
ENABLE_BOOTSTRAP_TABLES=false  # Disable all bootstrap tables
INIT_BOOTSTRAP=false           # Alternative flag name
```

**Option 2: Per-Database Bootstrap Control**
```bash
# Fine-grained control per database
PLATFORM_BOOTSTRAP=true
USERS_BOOTSTRAP=false
BILLING_BOOTSTRAP=false
```

### Development-Only Bootstrap Files

Separate development and production initialization using docker-compose.override.yml:

**File Structure:**
```
docker/
├── db/
│   ├── platform/
│   │   ├── init/              # Production-safe init scripts
│   │   │   └── 10-extensions.sql
│   │   └── dev-init/          # Development-only bootstrap
│   │       └── 20-bootstrap-tables.sql
│   ├── users/
│   │   ├── init/
│   │   └── dev-init/
│   │       └── 20-bootstrap-tables.sql
│   └── billing/
│       ├── init/
│       └── dev-init/
│           └── 20-bootstrap-tables.sql
```

**docker-compose.override.yml for Development:**
```yaml
version: '3.8'

services:
  db_platform:
    volumes:
      # Mount development bootstrap files only in development
      - ./docker/db/platform/dev-init:/docker-entrypoint-initdb.d/dev:ro
    environment:
      - ENABLE_BOOTSTRAP_TABLES=true

  db_users:
    volumes:
      - ./docker/db/users/dev-init:/docker-entrypoint-initdb.d/dev:ro
    environment:
      - ENABLE_BOOTSTRAP_TABLES=true

  db_billing:
    volumes:
      - ./docker/db/billing/dev-init:/docker-entrypoint-initdb.d/dev:ro
    environment:
      - ENABLE_BOOTSTRAP_TABLES=true
```

### Enhanced Entrypoint Script

Update database entrypoint scripts to respect environment flags:

```bash
#!/bin/bash
# docker/db/platform/docker-entrypoint-initdb.d/init.sh

set -e

# Check if bootstrap tables should be created
if [ "${ENABLE_BOOTSTRAP_TABLES:-true}" = "true" ] || [ "${INIT_BOOTSTRAP:-true}" = "true" ]; then
    echo "Creating bootstrap tables..."
    
    # Run development bootstrap if dev-init directory is mounted
    if [ -d "/docker-entrypoint-initdb.d/dev" ]; then
        echo "Running development bootstrap scripts..."
        for f in /docker-entrypoint-initdb.d/dev/*.sql; do
            [ -f "$f" ] && psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" < "$f"
        done
    fi
    
    echo "Bootstrap tables created successfully"
else
    echo "Bootstrap tables disabled via ENABLE_BOOTSTRAP_TABLES=false"
fi
```

### Data Migration Alternative

For production-safe bootstrap processes, use Django data migrations:

```python
# api/datasets/migrations/0002_bootstrap_platform_data.py
from django.db import migrations

def create_bootstrap_data(apps, schema_editor):
    """Create initial platform data via Django migration."""
    Dataset = apps.get_model('datasets', 'Dataset')
    Category = apps.get_model('datasets', 'Category')
    
    # Create initial categories
    categories = [
        {'name': 'Geospatial', 'description': 'Geographic and spatial datasets'},
        {'name': 'Environmental', 'description': 'Environmental monitoring data'},
    ]
    
    for cat_data in categories:
        Category.objects.get_or_create(**cat_data)

def reverse_bootstrap_data(apps, schema_editor):
    """Remove bootstrap data."""
    Category = apps.get_model('datasets', 'Category')
    Category.objects.filter(name__in=['Geospatial', 'Environmental']).delete()

class Migration(migrations.Migration):
    dependencies = [
        ('datasets', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(create_bootstrap_data, reverse_bootstrap_data),
    ]
```

### Production Configuration

For production deployments, avoid bootstrap SQL files entirely:

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  db_platform:
    volumes:
      # Only mount production-safe init scripts
      - ./docker/db/platform/init:/docker-entrypoint-initdb.d:ro
    environment:
      - ENABLE_BOOTSTRAP_TABLES=false  # Disable SQL bootstrap

  db_users:
    volumes:
      - ./docker/db/users/init:/docker-entrypoint-initdb.d:ro
    environment:
      - ENABLE_BOOTSTRAP_TABLES=false

  db_billing:
    volumes:
      - ./docker/db/billing/init:/docker-entrypoint-initdb.d:ro
    environment:
      - ENABLE_BOOTSTRAP_TABLES=false
```

**Benefits of This Approach:**
- **Safe Development**: Bootstrap data available in development without production risk
- **Environment Flexibility**: Easy to enable/disable bootstrap per environment
- **Migration Safety**: Django migrations provide reversible, version-controlled bootstrap
- **CI/CD Friendly**: No manual file management required during deployments

**Exact Bootstrap File Paths:**
- Platform: `./docker/db/platform/dev-init/20-bootstrap-tables.sql`
- Users: `./docker/db/users/dev-init/20-bootstrap-tables.sql`
- Billing: `./docker/db/billing/dev-init/20-bootstrap-tables.sql`

This configuration ensures bootstrap tables are available for development while keeping production deployments clean and migration-controlled.

## Development Scripts

The project includes both a convenient **Makefile** for common tasks and individual scripts for advanced usage.

### Quick Commands with Makefile

For easy development, use the provided Makefile targets:

```bash
# View all available commands
make help

# Core service management
make up                    # Start all services
make down                  # Stop all services
make clean                 # ⚠️  Stop services and remove volumes (requires confirmation)
make clean-unsafe          # Stop services and remove volumes WITHOUT confirmation

# Database management
make db-setup              # Setup databases (no migrations)
make db-setup-migrate      # Setup databases with migrations
make db-force              # ⚠️  Force rebuild databases (requires confirmation)
make db-force-unsafe       # Force rebuild WITHOUT confirmation (CI/CD only)
make db-test               # Test database connections
make db-logs DB=platform   # View specific database logs

# Development tasks
make migrate               # Run Django migrations for all databases
make migrate-single        # Run Django migrations (single database mode)
make shell                 # Django shell
make superuser             # Create Django superuser

# Service monitoring
make logs                  # View all service logs
make logs SERVICE=api      # View specific service logs
make status                # Check service status

# Safety & backup helpers
make backup-reminder       # Show backup recommendations before destructive operations
make show-data-status      # Show current database sizes and container status
make dry-run-clean         # Preview what 'clean' would remove without doing it
make dry-run-db-force      # Preview what 'db-force' would destroy without doing it
```

**⚠️ Destructive Operation Safety:**
- Commands marked with ⚠️ require interactive confirmation
- User must type exact confirmation phrase: `"yes, destroy data"`
- 30-second timeout for safety
- Use `-unsafe` variants only in CI/CD environments
- Always run `make backup-reminder` before destructive operations

### Individual Scripts (Advanced Usage)

For fine-grained control, use the individual scripts directly:

**Database Setup:**
```bash
# Complete database setup (no migrations by default)
./scripts/setup_databases.sh

# Setup with migrations (only after multi-DB configuration is complete)
./scripts/setup_databases.sh --run-migrations

# Force clean rebuild (destroys all data) - requires confirmation
./scripts/setup_databases.sh --force --verbose

# Force rebuild without confirmation (CI/CD environments only)
SKIP_CONFIRMATION=true ./scripts/setup_databases.sh --force --verbose
```

**Database Testing:**
```bash
# Test all database connections (Docker service mode - default)
./scripts/test_db_connections.sh --verbose

# Test using localhost ports (for external database tools)
./scripts/test_db_connections.sh --verbose --localhost

# Test specific database
./scripts/test_db_connections.sh --database platform

# Wait for databases with custom timeout
./scripts/wait-for-db.sh --timeout 120 --verbose
```

**Direct Commands:**
```bash
# View database logs
docker-compose logs -f db_platform
docker-compose logs -f db_users  
docker-compose logs -f db_billing

# Run migrations manually
docker-compose exec api python manage.py migrate --database=default
docker-compose exec api python manage.py migrate --database=users
docker-compose exec api python manage.py migrate --database=billing

# Access database shells
docker-compose exec db_platform psql -U postgres -d gis_platform
docker-compose exec db_users psql -U postgres -d gis_users
docker-compose exec db_billing psql -U postgres -d gis_billing
```

## Troubleshooting

### Accidental Data Loss Prevention

**Before running destructive commands:**
1. **Check what will be affected:**
   ```bash
   make show-data-status     # Show current database sizes
   make dry-run-db-force     # Preview what would be destroyed
   make dry-run-clean        # Preview what would be removed
   ```

2. **Create backups if needed:**
   ```bash
   make backup-reminder      # Show backup commands
   
   # Example database backup
   docker-compose exec db_platform pg_dump -U postgres gis_platform > platform_backup.sql
   docker-compose exec db_users pg_dump -U postgres gis_users > users_backup.sql
   docker-compose exec db_billing pg_dump -U postgres gis_billing > billing_backup.sql
   ```

3. **Understand the safety mechanisms:**
   - Interactive confirmation required for destructive operations
   - Must type exact phrase: `"yes, destroy data"`
   - 30-second timeout prevents accidental confirmations
   - Ctrl+C cancels operations safely

**If you accidentally confirmed a destructive operation:**
1. Immediately press Ctrl+C if the operation is still running
2. Check `make status` to see what was affected
3. Restore from backups if available
4. Re-run `make db-setup` to recreate empty databases

### Database Connection Issues

1. **Check container status:**
   ```bash
   docker-compose ps
   ```

2. **Check database logs:**
   ```bash
   docker-compose logs db_platform
   ```

3. **Test connectivity:**
   ```bash
   ./scripts/test_db_connections.sh --verbose
   ```

4. **Verify environment variables:**
   ```bash
   # Check if .env.development is loaded correctly
   docker-compose config
   ```

### Common Issues

**Port Already in Use:**
```bash
# Find process using port
netstat -tulpn | grep :5432
# Kill process or change port in docker-compose.yml
```

**Permission Denied:**
```bash
# Make scripts executable
chmod +x scripts/*.sh
```

**Migration Failures:**
```bash
# Check API container logs
docker-compose logs api

# Run migrations with verbose output (single database, default)
docker-compose exec api python manage.py migrate --verbosity=2

# Run multi-database migrations (only after multi-DB setup)
docker-compose exec api python manage.py migrate --verbosity=2 --database=default
docker-compose exec api python manage.py migrate --verbosity=2 --database=users
docker-compose exec api python manage.py migrate --verbosity=2 --database=billing
```

**Database Not Ready:**
```bash
# Check if containers are healthy
docker-compose ps

# Use proper database readiness check (replaces sleep commands)
./scripts/wait-for-db.sh --verbose --timeout 120

# Test connections after readiness
./scripts/test_db_connections.sh --verbose
```

## Database Management Tools

### Recommended Tools

- **pgAdmin**: Web-based PostgreSQL administration
- **DBeaver**: Universal database tool with excellent PostgreSQL support
- **psql**: Command-line PostgreSQL client (included in containers)

### DBeaver Configuration

Import these connection profiles for development:

**Platform Database:**
- Connection Type: PostgreSQL
- Host: localhost, Port: 5432
- Database: gis_platform
- Username: postgres
- Password: dev_platform_password

**Users Database:**  
- Connection Type: PostgreSQL
- Host: localhost, Port: 5433
- Database: gis_users
- Username: postgres
- Password: dev_users_password

**Billing Database:**
- Connection Type: PostgreSQL  
- Host: localhost, Port: 5434
- Database: gis_billing
- Username: postgres
- Password: dev_billing_password

## Security Considerations

### Development Environment

- All passwords in .env.development are for local development only
- Application users have limited privileges including DDL operations within schemas for Django migrations
- Each database is isolated with separate credentials
- Shell scripts use safe environment loading to prevent credential exposure

#### Application User Permissions

Application users are granted the following permissions to support Django ORM and migrations:

- **Schema Access**: USAGE and CREATE on assigned schemas
- **Table Operations**: SELECT, INSERT, UPDATE, DELETE on all tables
- **Sequence Operations**: USAGE, SELECT, UPDATE on all sequences (for auto-increment fields)
- **Default Privileges**: Automatic permissions on future tables and sequences

This permission model allows Django to:
- Run database migrations (CREATE/ALTER/DROP tables)
- Perform all standard ORM operations
- Manage sequences for auto-incrementing primary keys
- Create temporary tables for complex queries

### Production Preparation

- Change all passwords before production deployment
- Use environment-specific secrets management
- Configure proper network isolation
- Enable audit logging for sensitive operations
- Consider encryption for PII in users database
- Review database-level configuration settings for production workloads

## Performance Optimisation

### Connection Pooling

The platform is configured to use Django's built-in connection pooling. For production:
- Configure proper pool sizes in Django settings
- Consider using external connection poolers (pgbouncer) for high-traffic scenarios

### Query Optimisation

- Platform database includes PostGIS spatial indices
- Users database optimised for authentication queries
- Billing database configured for financial operation patterns

### Monitoring

Monitor database performance using:
```bash
# Check active connections
docker-compose exec db_platform psql -U postgres -d gis_platform -c "SELECT count(*) FROM pg_stat_activity;"

# Check database sizes
docker-compose exec db_platform psql -U postgres -d gis_platform -c "SELECT pg_size_pretty(pg_database_size('gis_platform'));"
```

## Multi-Database Django Architecture (Phase 1)

### Overview

The GIS Data Platform now implements a multi-database architecture with automatic routing and PII encryption capabilities. This is Phase 1 of the migration from a single-database setup to a secure, scalable three-database system.

### Database Architecture

**Three-Database Setup:**
- **Platform Database** (`default`): Main GIS data, datasets, search functionality, core Django apps (auth, contenttypes, admin, sessions)
- **Users Database** (`users`): User profiles, authentication data, PII (with encryption)
- **Billing Database** (`billing`): Subscriptions, payments, financial data (PCI-DSS considerations)

**Data Routing:**
- Models are automatically routed to appropriate databases based on their app labels
- `users` app models → `users` database
- `billing` app models → `billing` database
- All other apps → `default` (platform) database
- Cross-database relations are supported (e.g., billing models can reference User models)

**Cross-Database Relations - Important Limitations:**
⚠️  **Critical**: Cross-database foreign keys are supported at the Django ORM level but have significant limitations:
- **No Database-Level Enforcement**: Foreign key constraints are NOT created in the database schema
- **No Referential Integrity**: The database engine cannot guarantee data consistency across databases
- **Manual Validation Required**: Application code must handle orphaned records and data cleanup
- **Performance Considerations**: Cross-database joins may be less efficient than same-database operations
- **Backup/Restore Complexity**: Related data may be inconsistent during partial restore scenarios

**Best Practices for Cross-Database Relations:**
- Use cross-database FKs sparingly and only when necessary for business logic
- Implement application-level validation to ensure referential integrity
- Consider using UUIDs or other non-sequential identifiers for cross-database references
- Plan for eventual consistency rather than strict ACID compliance across databases
- Document all cross-database relationships for maintenance and debugging

### Environment Configuration

**New Environment Variables:**

```bash
# PII Encryption Key
PII_ENCRYPTION_KEY=your_secure_fernet_key_here

# All database environment variables from previous phase are used:
# PLATFORM_DB_*, USERS_DB_*, BILLING_DB_*
```

**Generating Encryption Keys:**

```bash
# Generate a secure Fernet key for PII encryption
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

**Important:** Use different encryption keys for different environments. Loss of encryption keys means loss of encrypted data.

### Development Workflow

**Database Migrations:**

```bash
# Run migrations for all databases (recommended)
python manage.py migrate                     # Platform database (default)
python manage.py migrate --database=users   # Users database
python manage.py migrate --database=billing # Billing database

# Run migrations for specific database only
python manage.py migrate --database=default datasets  # Dataset models to default database
```

**Database Shell Access:**

```bash
# Access specific databases via Django shell
python manage.py shell
>>> from django.db import connections
>>> platform_db = connections['default']
>>> users_db = connections['users']
>>> billing_db = connections['billing']
```

### PII Encryption

**EncryptedCharField Usage:**

```python
from api.core.encryption import EncryptedCharField

class UserProfile(models.Model):
    # Regular fields stored as plaintext
    username = models.CharField(max_length=150)
    
    # PII fields automatically encrypted before database storage
    full_name = EncryptedCharField(max_length=200)
    phone_number = EncryptedCharField(max_length=50, blank=True)
    
    # Use different encryption key if needed
    sensitive_notes = EncryptedCharField(key_name='CUSTOM_KEY', blank=True)
```

**Encryption Features:**
- Automatic encryption/decryption on database operations
- Graceful handling of key rotation scenarios
- Development-friendly fallbacks with warnings
- Support for multiple encryption keys

### Testing

**Running Tests:**

```bash
# Run tests (uses SQLite test databases for speed)
python manage.py test api.core.tests

# Test specific components
python manage.py test api.core.tests.EncryptionUtilsTests
python manage.py test api.core.tests.DatabaseRouterTests
```

**Test Database Setup:**
- Tests use SQLite databases for performance
- Tests cover encryption utilities, database routing, and configuration loading
- Comprehensive coverage of edge cases and error conditions

### Security Considerations

**Encryption Best Practices:**
- Use unique, secure keys for each environment
- Store encryption keys securely (never in code repositories)
- Implement key rotation procedures for production environments
- Monitor encryption/decryption operations for errors

**Multi-Database Security:**
- Each database has separate credentials and access controls
- PII data is isolated in the users database with encryption
- Billing data is isolated for PCI-DSS compliance considerations
- Cross-database queries are controlled through the routing system

### Migration from Single Database

**Current Status (Phase 1):**
- Database routing infrastructure is implemented and active
- Encryption utilities are available for use
- Existing code continues to work with backward compatibility
- No model changes required yet - routing happens transparically

**What Developers Should Expect:**
- All existing Django operations work normally
- Models are automatically routed to appropriate databases
- New PII fields can use `EncryptedCharField` immediately
- Migration commands now support `--database` flag for specific databases

**Future Phases:**
- Phase 2: Model migration and PII field encryption
- Phase 3: Cross-database optimization and advanced features
- Phase 4: Production deployment and monitoring setup

## Schema-Based User Models

The platform now implements schema-based user models that split user data across PostgreSQL schemas for better organisation, security, and compliance. This is Phase 1 of the user model refactoring.

### Model Architecture

The new user models split the monolithic `UserProfile` into four logical components:

| Model | Schema | Purpose | Database |
|-------|--------|---------|-----------|
| `UserAccount` | accounts | Core account information, subscriptions, API keys | users |
| `UserPII` | pii | Encrypted personally identifiable information | users |
| `UserPreferences` | accounts | User preferences, themes, notifications | users |
| `UserSubscription` | accounts | Stripe integration, billing information | users |

### Schema Organisation

**accounts Schema:**
- General user account data that is not considered highly sensitive
- Subscription information, API keys, account status
- User preferences and settings
- Fast queries for authentication and authorisation

**pii Schema:**
- Encrypted personally identifiable information
- Names, addresses, phone numbers
- GDPR compliance features (data retention, anonymisation)
- Restricted access and audit logging

**security Schema:**
- Reserved for future security-related features
- Audit logs, security events, access tokens
- Not currently populated but schema exists

### UUID-Based Relationships

The new models use UUID-based relationships instead of foreign keys for cross-database compatibility:

```python
# UserAccount has a separate UUID for external references
class UserAccount(BaseModel):
    user_account_id = models.UUIDField(default=uuid.uuid4, unique=True)
    username = models.CharField(max_length=150, unique=True)

# Other models reference via UUID, not ForeignKey
class UserPII(BaseModel):
    account_id = models.UUIDField()  # References UserAccount.user_account_id
```

### Database Migrations

**Schema Creation Migration:**
```bash
# Creates PostgreSQL schemas and permissions
python manage.py migrate users 0008_create_schemas --database=users
```

**Model Creation Migration:**
```bash
# Creates tables in appropriate schemas
python manage.py migrate users 0009_new_user_models --database=users
```

### PII Encryption Guidelines

All personally identifiable information is encrypted using `EncryptedCharField`:

```python
class UserPII(BaseModel):
    first_name = EncryptedCharField(max_length=100, blank=True)
    last_name = EncryptedCharField(max_length=100, blank=True)
    address_line1 = EncryptedCharField(max_length=255, blank=True)
    # ... other PII fields
```

**Encryption Requirements:**
- `PII_ENCRYPTION_KEY` environment variable must be set
- Uses Fernet encryption with key rotation support
- Automatic encryption/decryption in Django ORM operations

**Working with Encrypted Fields in Development:**
```python
# Create PII record
from users.models_new import UserPII
pii = UserPII.objects.create(
    account_id=account_uuid,
    first_name='John',  # Automatically encrypted
    last_name='Smith'   # Automatically encrypted
)

# Read encrypted data (automatically decrypted)
print(pii.first_name)  # Output: 'John'

# Query encrypted fields (limited functionality)
# Note: Cannot query by encrypted field content directly
pii_records = UserPII.objects.filter(account_id=account_uuid)
```

### Custom Database Managers

All models use custom managers that ensure proper database routing:

```python
from users.models_new import UserAccount, UserPII

# Automatically routes to users database
account = UserAccount.objects.get(username='testuser')
pii = UserPII.objects.get_for_account(account.user_account_id)
```

**Manager Methods:**
- `UserAccountManager.get_by_django_user()` - Link to Django User
- `UserPIIManager.get_for_account()` - Retrieve PII by account UUID
- `UserPIIManager.anonymise_for_account()` - GDPR compliance
- `UserPreferencesManager.get_or_create_for_account()` - Default preferences
- `UserSubscriptionManager.get_active_for_account()` - Active subscriptions

### Testing Schema-Based Models

Run tests specifically for the new models:

```bash
# Run all new model tests
python manage.py test users.tests_new_models --database=users

# Run specific test cases
python manage.py test users.tests_new_models.NewUserModelsTestCase.test_database_routing --database=users
python manage.py test users.tests_new_models.NewUserModelsTestCase.test_user_pii_creation_and_encryption --database=users
```

**Test Coverage:**
- Database routing validation
- UUID relationship handling
- PII encryption/decryption
- Custom manager methods
- Schema validation
- GDPR compliance features

### Django Admin Interface

The new models include secure Django admin interfaces:

```bash
# Access via Django admin at /admin/
# Models appear under "Users" app section
```

**Security Features:**
- PII viewing restricted to superusers only
- Encrypted field status indicators
- Warning messages for sensitive data
- Clickable links between related models
- Database routing handled automatically

### Migration Path Documentation

This is Phase 1 of the user model refactoring. The migration path is:

**Phase 1: ✅ Schema-Based Models**
- New models created in schema-qualified tables
- Custom managers with database routing
- Comprehensive test suite
- Django admin interfaces
- Documentation updated

**Phase 2: Data Migration (Future)**
- Migrate data from old `UserProfile` to new models
- Update existing codebase to use new models
- Maintain backward compatibility during transition

**Phase 3: Cleanup (Future)**
- Remove old models and migrations
- Update all references to use new models
- Remove backward compatibility code

**Development Guidelines:**
- Use new models (`users.models_new`) for all new user-related features
- Do not add fields to old `UserProfile` model
- Test all user-related code with both model sets during transition
- Ensure GDPR compliance with PII encryption for new features

### Troubleshooting Schema-Based Models

**Common Issues:**

1. **Schema Creation Problems:**
   ```bash
   # Check if schemas exist
   python manage.py dbshell --database=users
   \dn  # List schemas in PostgreSQL
   ```

2. **Database Routing Issues:**
   ```bash
   # Test model routing
   python manage.py shell
   >>> from users.models_new import UserAccount
   >>> print(UserAccount.objects.db)  # Should show 'users'
   ```

3. **Encryption Key Problems:**
   ```bash
   # Verify encryption key is set
   python manage.py shell -c "
   from django.conf import settings
   print('PII Key available:', bool(settings.ENCRYPTION_KEYS.get('PII')))
   "
   ```

4. **UUID Relationship Debugging:**
   ```python
   # Debug UUID relationships
   from users.models_new import UserAccount, UserPII
   
   account = UserAccount.objects.first()
   print(f"Account UUID: {account.user_account_id}")
   
   pii = UserPII.objects.filter(account_id=account.user_account_id)
   print(f"Related PII records: {pii.count()}")
   ```

### Troubleshooting

**Common Issues:**

1. **Migration Routing Errors:**
   ```bash
   # Ensure migrations run on correct databases
   python manage.py showmigrations --database=users
   python manage.py showmigrations --database=billing
   ```

2. **Encryption Key Errors:**
   ```bash
   # Check if encryption key is properly configured
   python manage.py shell -c "from django.conf import settings; print(settings.ENCRYPTION_KEYS)"
   ```

3. **Database Connection Issues:**
   ```bash
   # Test database connections
   ./scripts/test_db_connections.sh --verbose
   ```

4. **Router Debugging:**
   ```bash
   # Enable debug logging for database routing
   export DJANGO_LOG_LEVEL=DEBUG
   ```

**Development Tips:**
- Use different encryption keys for development and production
- Test encryption operations thoroughly before deploying
- Monitor database routing in development to ensure models go to correct databases
- Keep backup procedures updated for multiple databases

### Development Environment Setup

**Additional Dependencies:**
The system now requires the `cryptography` library for PII encryption:

```bash
pip install -r requirements.txt  # Includes cryptography>=42.0.0
```

**Configuration Verification:**
```bash
# Verify multi-database setup
python manage.py shell -c "
from django.db import connections
print('Available databases:', list(connections.databases.keys()))
print('Database routers:', __import__('django.conf', fromlist=['settings']).settings.DATABASE_ROUTERS)
"
```

## Additional Resources

- [Database Schema Documentation](database/schema.md)
- [API Database Routers](../api/core/db_routers.py)
- [Encryption Utilities](../api/core/encryption.py)
- [Core Tests](../api/core/tests.py)
- [Docker Compose Configuration](../docker-compose.yml)
- [Environment Configuration](../.env.example)