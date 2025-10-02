#!/bin/bash
# Database setup automation script for multi-database architecture

set -e

# Logging functions
log_info() {
    echo "[INFO] $1"
}

log_error() {
    echo "[ERROR] $1" >&2
}

log_verbose() {
    if [ "$VERBOSE" = true ]; then
        echo "[VERBOSE] $1"
    fi
}

log_success() {
    echo "[SUCCESS] $1"
}

# Default values
VERBOSE=false
FORCE=false
SKIP_MIGRATIONS=true
RUN_MIGRATIONS=false
SKIP_CONFIRMATION=${SKIP_CONFIRMATION:-false}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --verbose)
            VERBOSE=true
            shift
            ;;
        --force)
            FORCE=true
            shift
            ;;
        --skip-migrations)
            SKIP_MIGRATIONS=true
            shift
            ;;
        --run-migrations)
            RUN_MIGRATIONS=true
            SKIP_MIGRATIONS=false
            shift
            ;;
        --skip-confirmation)
            SKIP_CONFIRMATION=true
            shift
            ;;
        -h|--help)
            echo "Database Setup Script for Multi-Database Architecture"
            echo ""
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --verbose         Enable verbose logging"
            echo "  --force          Force rebuild of databases (requires confirmation)"
            echo "  --skip-migrations Skip Django migrations (default)"
            echo "  --run-migrations  Run Django migrations (use only after multi-DB setup)"
            echo "  --skip-confirmation Skip interactive confirmation (CI/CD environments only)"
            echo "  -h, --help       Show this help message"
            echo ""
            echo "This script will:"
            echo "  1. Start all database containers"
            echo "  2. Wait for databases to be ready"
            echo "  3. Run Django migrations for each database"
            echo "  4. Test database connections"
            echo ""
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            echo "Use --help for usage information"
            exit 1
            ;;
    esac
done

# Load environment variables safely
set -a
if [ -f .env.development ]; then
    . ./.env.development
    log_info "Loaded .env.development"
elif [ -f .env ]; then
    . ./.env
    log_info "Loaded .env"
else
    log_error "No environment file found (.env.development or .env)"
    log_info "Copy .env.example to .env.development and configure your settings"
    exit 1
fi
set +a

# Check if Docker is running
check_docker() {
    if ! docker info >/dev/null 2>&1; then
        log_error "Docker is not running. Please start Docker and try again."
        exit 1
    fi
    log_verbose "Docker is running"
}

# Stop and remove existing containers if force flag is set
cleanup_containers() {
    if [ "$FORCE" = true ]; then
        # Check for confirmation unless explicitly skipped
        if [ "$SKIP_CONFIRMATION" != true ]; then
            # Check if confirm-action.sh script exists
            if [ -f "scripts/confirm-action.sh" ]; then
                log_info "Force flag set - requesting confirmation for database cleanup..."
                
                # Use the confirmation script
                if ! ./scripts/confirm-action.sh "destroy ALL database containers and volumes (Platform, Users, Billing)"; then
                    log_error "Database cleanup cancelled by user"
                    exit 1
                fi
            else
                # Fallback to basic confirmation if script doesn't exist
                log_info "Force flag set - performing database cleanup..."
                log_info "WARNING: This will destroy database data only!"
                echo ""
                echo "⚠️  DESTRUCTIVE OPERATION WARNING ⚠️"
                echo "This will PERMANENTLY DELETE:"
                echo "  • Platform database (all GIS datasets and search data)"
                echo "  • Users database (all user profiles and authentication data)"
                echo "  • Billing database (all subscription and payment data)"
                echo ""
                echo "This operation CANNOT BE UNDONE!"
                echo ""
                read -p "Are you absolutely sure? Type 'yes' to continue: " confirmation
                
                if [ "$confirmation" != "yes" ]; then
                    log_error "Database cleanup cancelled"
                    exit 1
                fi
            fi
        else
            log_info "Force flag set - skipping confirmation (--skip-confirmation enabled)"
            log_info "WARNING: This will destroy database data only!"
        fi
        
        # Proceed with cleanup
        log_info "Proceeding with database cleanup..."
        
        # Stop and remove only database containers
        docker-compose rm -sfv db_platform db_users db_billing 2>/dev/null || true
        
        # Remove only database volumes (preserve Strapi, frontend, etc.)
        local db_volumes=$(docker volume ls -q | grep -E "(platform_db_data|users_db_data|billing_db_data)" || true)
        if [ -n "$db_volumes" ]; then
            echo "$db_volumes" | xargs docker volume rm 2>/dev/null || true
            log_verbose "Database volumes removed: $db_volumes"
        else
            log_verbose "No database volumes found to remove"
        fi
        
        log_success "Database cleanup completed - other services preserved"
    fi
}

# Start database services
start_databases() {
    log_info "Starting database services..."
    
    # Start all database services
    if ! docker-compose up -d db_platform db_users db_billing; then
        log_error "Failed to start database services"
        exit 1
    fi
    
    log_success "Database containers started"
}

# Wait for all databases to be ready using proper readiness checks
wait_for_databases() {
    log_info "Waiting for databases to be ready..."
    
    # Check if wait-for-db script exists
    if [ ! -f "scripts/wait-for-db.sh" ]; then
        log_error "wait-for-db.sh script not found"
        log_info "Falling back to basic readiness checks..."
        
        # Fallback to original implementation with improved timing
        for service in db_platform db_users db_billing; do
            log_verbose "Waiting for $service database..."
            
            local attempts=0
            local max=60  # Increased from 30 to 60 attempts
            
            while ! docker-compose exec -T "$service" pg_isready -U postgres >/dev/null 2>&1; do
                attempts=$((attempts+1))
                if [ "$attempts" -ge "$max" ]; then
                    log_error "Timeout waiting for $service database"
                    return 1
                fi
                
                log_verbose "Attempt $attempts/$max: $service not ready yet..."
                sleep 2
            done
            
            log_verbose "$service database is ready"
        done
        
        log_success "All databases are ready"
        return 0
    fi
    
    # Make sure the script is executable
    chmod +x scripts/wait-for-db.sh
    
    # Use the dedicated wait-for-db script with proper configuration
    local db_services="db_platform db_users db_billing"
    local timeout=120  # 2 minutes total timeout
    local interval=2   # Check every 2 seconds
    
    if [ "$VERBOSE" = true ]; then
        export VERBOSE=true
        if ! ./scripts/wait-for-db.sh --timeout "$timeout" --interval "$interval" $db_services; then
            log_error "Database readiness check failed"
            return 1
        fi
    else
        if ! ./scripts/wait-for-db.sh --timeout "$timeout" --interval "$interval" $db_services; then
            log_error "Database readiness check failed"
            return 1
        fi
    fi
    
    log_success "All databases are ready"
}

# Run Django migrations
run_migrations() {
    if [ "$SKIP_MIGRATIONS" = true ]; then
        log_info "Skipping Django migrations (migrations disabled by default)"
        log_info "Use --run-migrations to enable migrations after multi-DB setup is complete"
        return 0
    fi
    
    if [ "$RUN_MIGRATIONS" = true ]; then
        log_info "Running Django migrations..."
        
        # Start API container if not running (needed for migrations)
        if ! docker-compose ps api | grep -q "Up"; then
            log_verbose "Starting API container for migrations..."
            docker-compose up -d api
            
            # Wait for API container to be ready with proper health check
            log_verbose "Waiting for API container to be ready..."
            local api_attempts=0
            local api_max=30
            while ! docker-compose exec -T api python -c "import django; print('Django ready')" >/dev/null 2>&1; do
                api_attempts=$((api_attempts+1))
                if [ "$api_attempts" -ge "$api_max" ]; then
                    log_error "Timeout waiting for API container"
                    return 1
                fi
                log_verbose "API container not ready yet (attempt $api_attempts/$api_max)..."
                sleep 2
            done
            log_verbose "API container is ready"
        fi
        
        # Run migrations for each database (multi-DB setup)
        log_verbose "Running migrations for platform database..."
        if ! docker-compose exec api python manage.py migrate --database=default; then
            log_error "Platform database migrations failed"
            return 1
        fi
        
        log_verbose "Running migrations for users database..."
        if ! docker-compose exec api python manage.py migrate --database=users; then
            log_error "Users database migrations failed"
            return 1
        fi
        
        log_verbose "Running migrations for billing database..."
        if ! docker-compose exec api python manage.py migrate --database=billing; then
            log_error "Billing database migrations failed"
            return 1
        fi
        
        log_success "All multi-database migrations completed successfully"
    else
        # Default behavior - run standard migrations for backward compatibility
        log_info "Running standard Django migrations (single database)..."
        
        # Start API container if not running (needed for migrations)
        if ! docker-compose ps api | grep -q "Up"; then
            log_verbose "Starting API container for migrations..."
            docker-compose up -d api
            
            # Wait for API container to be ready with proper health check
            log_verbose "Waiting for API container to be ready..."
            local api_attempts=0
            local api_max=30
            while ! docker-compose exec -T api python -c "import django; print('Django ready')" >/dev/null 2>&1; do
                api_attempts=$((api_attempts+1))
                if [ "$api_attempts" -ge "$api_max" ]; then
                    log_error "Timeout waiting for API container"
                    return 1
                fi
                log_verbose "API container not ready yet (attempt $api_attempts/$api_max)..."
                sleep 2
            done
            log_verbose "API container is ready"
        fi
        
        # Run standard migrations without --database flag
        if ! docker-compose exec api python manage.py migrate; then
            log_error "Standard database migrations failed"
            return 1
        fi
        
        log_success "Standard migrations completed successfully"
    fi
}

# Test database connections using test script
test_connections() {
    log_info "Testing database connections..."
    
    if [ ! -f "scripts/test_db_connections.sh" ]; then
        log_error "Database connection test script not found"
        return 1
    fi
    
    if ! chmod +x scripts/test_db_connections.sh; then
        log_error "Failed to make test script executable"
        return 1
    fi
    
    if [ "$VERBOSE" = true ]; then
        if ! ./scripts/test_db_connections.sh --verbose --docker-services; then
            log_error "Database connection tests failed"
            return 1
        fi
    else
        if ! ./scripts/test_db_connections.sh --docker-services; then
            log_error "Database connection tests failed"
            return 1
        fi
    fi
    
    log_success "Database connection tests passed"
}

# Create Django superuser (optional helper)
create_superuser() {
    log_info "Creating Django superuser (optional)..."
    
    if docker-compose exec api python manage.py shell -c "
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'admin')
    print('Superuser created: admin/admin')
else:
    print('Superuser already exists')
" 2>/dev/null; then
        log_success "Superuser setup completed"
    else
        log_verbose "Superuser creation skipped or failed"
    fi
}

# Display connection information
show_connection_info() {
    log_info "Database Connection Information:"
    echo ""
    echo "Platform Database (Main GIS Data):"
    echo "  Host: localhost"
    echo "  Port: ${PLATFORM_DB_PORT:-5432}"
    echo "  Database: ${PLATFORM_DB_NAME}"
    echo "  User: ${PLATFORM_DB_USER}"
    echo ""
    echo "Users Database (Authentication & Profiles):"
    echo "  Host: localhost"
    echo "  Port: ${USERS_DB_PORT:-5433}"
    echo "  Database: ${USERS_DB_NAME}"
    echo "  User: ${USERS_DB_USER}"
    echo ""
    echo "Billing Database (Subscriptions & Payments):"
    echo "  Host: localhost"
    echo "  Port: ${BILLING_DB_PORT:-5434}"
    echo "  Database: ${BILLING_DB_NAME}"
    echo "  User: ${BILLING_DB_USER}"
    echo ""
    echo "Use these settings in your database management tools."
    echo "Application users have limited privileges for enhanced security."
}

# Main setup workflow
main() {
    log_info "Starting multi-database setup process..."
    echo ""
    
    # Pre-flight checks
    check_docker
    
    # Setup workflow
    cleanup_containers
    start_databases
    wait_for_databases
    
    if ! run_migrations; then
        log_error "Migration process failed"
        exit 1
    fi
    
    if ! test_connections; then
        log_error "Connection tests failed"
        exit 1
    fi
    
    # Optional helper tasks
    create_superuser
    
    echo ""
    log_success "Multi-database setup completed successfully!"
    echo ""
    show_connection_info
}

# Run main function
main "$@"