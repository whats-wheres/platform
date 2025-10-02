#!/bin/bash
# Database connectivity testing script for multi-database architecture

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

# Script configuration
VERBOSE=false
DATABASE=""
USE_DOCKER_SERVICES=${USE_DOCKER_SERVICES:-true}

# Load environment variables safely
set -a
if [ -f .env.development ]; then
    . ./.env.development
    log_verbose "Loaded .env.development"
elif [ -f .env ]; then
    . ./.env
    log_verbose "Loaded .env"
else
    log_error "No environment file found (.env.development or .env)"
    log_info "Copy .env.example and configure your settings"
    exit 1
fi
set +a

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --verbose)
            VERBOSE=true
            shift
            ;;
        --database)
            DATABASE="$2"
            shift 2
            ;;
        --docker-services)
            USE_DOCKER_SERVICES=true
            shift
            ;;
        --localhost)
            USE_DOCKER_SERVICES=false
            shift
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--verbose] [--database platform|users|billing] [--docker-services|--localhost]"
            exit 1
            ;;
    esac
done

# Helper function to execute psql commands
psql_exec() {
    local host=$1
    local port=$2
    local user=$3
    local password=$4
    local database=$5
    local service_name=$6
    local command=$7
    
    if [ "$USE_DOCKER_SERVICES" = true ] && [ -n "$service_name" ]; then
        # Use docker-compose exec for service-based connectivity
        PGPASSWORD=$password docker-compose exec -T $service_name psql -U $user -d $database -c "$command"
    else
        # Use localhost with exposed ports
        PGPASSWORD=$password psql -h $host -p $port -U $user -d $database -c "$command"
    fi
}

# Wait for database to be ready
wait_for_database() {
    local host=$1
    local port=$2
    local user=$3
    local database=$4
    local service_name=$5
    local max_attempts=30
    local attempt=0

    if [ "$USE_DOCKER_SERVICES" = true ] && [ -n "$service_name" ]; then
        log_verbose "Waiting for $database via Docker service $service_name to be ready..."
        
        while [ $attempt -lt $max_attempts ]; do
            if docker-compose exec -T $service_name pg_isready -U $user -d $database 2>/dev/null; then
                log_verbose "$database is ready via Docker service"
                return 0
            fi
            
            attempt=$((attempt + 1))
            log_verbose "Attempt $attempt/$max_attempts: $database not ready yet via Docker service..."
            sleep 2
        done
    else
        log_verbose "Waiting for $database on $host:$port to be ready..."
        
        while [ $attempt -lt $max_attempts ]; do
            if pg_isready -h $host -p $port -U $user -d $database 2>/dev/null; then
                log_verbose "$database is ready"
                return 0
            fi
            
            attempt=$((attempt + 1))
            log_verbose "Attempt $attempt/$max_attempts: $database not ready yet..."
            sleep 2
        done
    fi
    
    log_error "Timeout waiting for $database to be ready"
    return 1
}

# Test database connection and operations
test_database() {
    local db_name=$1
    local host=$2
    local port=$3
    local su_user=$4
    local su_password=$5
    local app_user=$6
    local app_password=$7
    local database=$8
    local service_name=$9
    
    log_info "Testing $db_name database connection..."
    
    # Wait for database to be ready
    if ! wait_for_database $host $port $su_user $database $service_name; then
        log_error "$db_name database is not ready"
        return 1
    fi
    
    # Test superuser connection
    log_verbose "Testing superuser connection to $db_name..."
    if ! psql_exec $host $port $su_user $su_password $database $service_name "SELECT 1;" >/dev/null 2>&1; then
        log_error "Superuser connection failed for $db_name"
        return 1
    fi
    log_verbose "Superuser connection successful for $db_name"
    
    # Test application user connection
    log_verbose "Testing application user connection to $db_name..."
    if ! psql_exec $host $port $app_user $app_password $database $service_name "SELECT 1;" >/dev/null 2>&1; then
        log_error "Application user connection failed for $db_name"
        return 1
    fi
    log_verbose "Application user connection successful for $db_name"
    
    # Before running test_sql, verify schemas exist
    if [ "$db_name" = "Users" ]; then
        log_verbose "Checking required schemas for Users database before testing operations..."
        for schema_name in accounts pii security; do
            schema_check="SELECT 1 FROM information_schema.schemata WHERE schema_name = '$schema_name'"
            if ! psql_exec "$host" "$port" "$su_user" "$su_password" "$database" "$service_name" "$schema_check" >/dev/null 2>&1; then
                log_error "Required schema '$schema_name' missing in Users database"
                return 1
            fi
            log_verbose "Schema '$schema_name' verified in Users database"
        done
    fi
    
    # Test basic SQL operations with application user
    log_verbose "Testing basic SQL operations for $db_name..."
    local test_sql
    if [ "$db_name" = "Users" ]; then
        # Use accounts schema for Users database to test schema separation
        test_sql="CREATE TABLE IF NOT EXISTS accounts.test_table (id SERIAL PRIMARY KEY, name VARCHAR(100));
            INSERT INTO accounts.test_table (name) VALUES ('test');
            SELECT name FROM accounts.test_table WHERE name = 'test';
            UPDATE accounts.test_table SET name = 'updated' WHERE name = 'test';
            DELETE FROM accounts.test_table WHERE name = 'updated';
            DROP TABLE accounts.test_table;"
    else
        # Use public schema for Platform and Billing databases
        test_sql="CREATE TABLE IF NOT EXISTS test_table (id SERIAL PRIMARY KEY, name VARCHAR(100));
            INSERT INTO test_table (name) VALUES ('test');
            SELECT name FROM test_table WHERE name = 'test';
            UPDATE test_table SET name = 'updated' WHERE name = 'test';
            DELETE FROM test_table WHERE name = 'updated';
            DROP TABLE test_table;"
    fi
    if ! psql_exec $host $port $app_user $app_password $database $service_name "$test_sql" >/dev/null 2>&1; then
        log_error "Basic SQL operations failed for $db_name"
        return 1
    fi
    log_verbose "Basic SQL operations successful for $db_name"
    
    # Verify extensions are installed with count validation
    log_verbose "Checking required extensions for $db_name..."
    local extensions_check
    local expected_count
    if [ "$db_name" = "Platform" ]; then
        extensions_check="SELECT COUNT(*) FROM pg_extension WHERE extname IN ('postgis', 'vector', 'uuid-ossp');"
        expected_count=3
    else
        extensions_check="SELECT COUNT(*) FROM pg_extension WHERE extname IN ('uuid-ossp', 'pgcrypto');"
        expected_count=2
    fi
    
    local actual_count
    if [ "$USE_DOCKER_SERVICES" = true ] && [ -n "$service_name" ]; then
        actual_count=$(PGPASSWORD=$su_password docker-compose exec -T $service_name psql -U $su_user -d $database -Atc "$extensions_check" 2>/dev/null | tr -d '\r')
    else
        actual_count=$(PGPASSWORD=$su_password psql -h $host -p $port -U $su_user -d $database -Atc "$extensions_check" 2>/dev/null | tr -d '\r')
    fi
    
    if [ -z "$actual_count" ] || [ "$actual_count" != "$expected_count" ]; then
        log_error "Extension verification failed for $db_name: expected $expected_count extensions, found $actual_count"
        return 1
    fi
    log_verbose "Required extensions verified for $db_name ($actual_count/$expected_count extensions present)"
    
    log_info "✓ $db_name database: All tests passed"
    return 0
}

# Main testing logic
main() {
    local exit_code=0
    
    log_info "Starting database connectivity tests..."
    
    # Compute hosts based on USE_DOCKER_SERVICES setting
    local platform_host="${PLATFORM_DB_HOST:-localhost}"
    local users_host="${USERS_DB_HOST:-localhost}"
    local billing_host="${BILLING_DB_HOST:-localhost}"
    
    # Force localhost for host-based connectivity (non-Docker service mode)
    if [ "$USE_DOCKER_SERVICES" != "true" ]; then
        platform_host="localhost"
        users_host="localhost"
        billing_host="localhost"
        log_verbose "Using localhost for all database connections (host-based mode)"
    else
        log_verbose "Using configured hostnames for Docker service mode"
    fi
    
    # Get configurable ports
    local platform_port="${PLATFORM_DB_PORT:-5432}"
    local users_port="${USERS_DB_PORT:-5433}"
    local billing_port="${BILLING_DB_PORT:-5434}"
    
    if [ -z "$DATABASE" ] || [ "$DATABASE" = "platform" ]; then
        if ! test_database "Platform" "$platform_host" "$platform_port" "$PLATFORM_DB_USER" "$PLATFORM_DB_PASSWORD" "gis_platform_app" "$PLATFORM_DB_APP_PASSWORD" "$PLATFORM_DB_NAME" "db_platform"; then
            exit_code=1
        fi
    fi
    
    if [ -z "$DATABASE" ] || [ "$DATABASE" = "users" ]; then
        if ! test_database "Users" "$users_host" "$users_port" "$USERS_DB_USER" "$USERS_DB_PASSWORD" "gis_users_app" "$USERS_DB_APP_PASSWORD" "$USERS_DB_NAME" "db_users"; then
            exit_code=1
        fi
    fi
    
    if [ -z "$DATABASE" ] || [ "$DATABASE" = "billing" ]; then
        if ! test_database "Billing" "$billing_host" "$billing_port" "$BILLING_DB_USER" "$BILLING_DB_PASSWORD" "gis_billing_app" "$BILLING_DB_APP_PASSWORD" "$BILLING_DB_NAME" "db_billing"; then
            exit_code=1
        fi
    fi
    
    if [ $exit_code -eq 0 ]; then
        log_info "🎉 All database connectivity tests passed!"
    else
        log_error "❌ Some database connectivity tests failed"
    fi
    
    exit $exit_code
}

# Run main function
main