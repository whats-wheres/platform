#!/bin/bash

# Environment Setup Script for Database Normalization Deployment
# References: docs/database-normalization/README.md
# Purpose: Configure deployment environment and validate prerequisites

set -euo pipefail

# Configuration
LOG_FILE="${DEPLOY_LOG_DIR:-/var/log/deployment}/deployment-setup.log"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')

# Colours for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Colour

# Logging function
log() {
    local level=$1
    shift
    echo -e "${TIMESTAMP} [${level}] $*" | tee -a "${LOG_FILE}"
}

log_info() { log "INFO" "${BLUE}$*${NC}"; }
log_warn() { log "WARN" "${YELLOW}$*${NC}"; }
log_error() { log "ERROR" "${RED}$*${NC}"; }
log_success() { log "SUCCESS" "${GREEN}$*${NC}"; }

# Error handling
error_exit() {
    log_error "Script failed: $1"
    exit 1
}

# Validation functions
validate_environment() {
    log_info "Validating production environment configuration..."
    
    # Check if we're in the correct directory
    if [[ ! -f "$PROJECT_ROOT/docker-compose.yml" ]]; then
        error_exit "Not in project root directory. Expected docker-compose.yml file."
    fi
    
    # Validate environment variables
    local required_vars=("DATABASE_URL" "DJANGO_SETTINGS_MODULE" "SECRET_KEY")
    for var in "${required_vars[@]}"; do
        if [[ -z "${!var:-}" ]]; then
            error_exit "Required environment variable $var is not set"
        fi
    done
    
    log_success "Environment validation completed"
}

install_dependencies() {
    log_info "Installing required dependencies..."
    
    # Check if Docker is installed and running
    if ! command -v docker &> /dev/null; then
        error_exit "Docker is not installed"
    fi
    
    if ! docker info &> /dev/null; then
        error_exit "Docker is not running"
    fi
    
    # Check if Docker Compose is available
    if ! command -v docker-compose &> /dev/null; then
        error_exit "Docker Compose is not installed"
    fi
    
    # Install Python dependencies for deployment scripts
    log_info "Installing Python dependencies for deployment scripts..."
    pip install --quiet psycopg2-binary requests python-dotenv
    
    log_success "Dependencies installation completed"
}

setup_permissions() {
    log_info "Configuring database and file system permissions..."
    
    # Ensure deployment scripts are executable
    chmod +x "$SCRIPT_DIR"/*.sh
    chmod +x "$SCRIPT_DIR"/*.py
    
    # Create necessary directories with proper permissions
    mkdir -p "${DEPLOY_LOG_DIR:-/var/log/deployment}"
    mkdir -p /tmp/deployment-backups
    
    # Set appropriate permissions
    chmod 755 "${DEPLOY_LOG_DIR:-/var/log/deployment}"
    chmod 755 /tmp/deployment-backups
    
    log_success "Permissions configuration completed"
}

configure_services() {
    log_info "Configuring application and database services..."
    
    # Start services if not already running
    cd "$PROJECT_ROOT"
    
    # Check if services are running
    if ! docker-compose ps | grep -q "Up"; then
        log_info "Starting services..."
        docker-compose up -d
        
        # Wait for services to be ready
        log_info "Waiting for services to be ready..."
        sleep 30
        
        # Validate services are healthy
        if ! docker-compose ps | grep -q "Up"; then
            error_exit "Failed to start services"
        fi
    fi
    
    log_success "Services configuration completed"
}

validate_network() {
    log_info "Validating network connectivity and firewall rules..."
    
    # Test database connectivity
    if ! docker-compose exec -T api python -c "import django; django.setup(); from django.db import connection; connection.ensure_connection()"; then
        error_exit "Cannot connect to database"
    fi
    
    # Test external network connectivity (for monitoring)
    if ! curl -s --max-time 10 https://httpbin.org/status/200 > /dev/null; then
        log_warn "External network connectivity test failed - monitoring may be affected"
    fi
    
    log_success "Network validation completed"
}

validate_ssl_certificates() {
    log_info "Validating SSL certificates..."
    
    # Check if SSL certificates exist and are valid
    if [[ -f "/etc/ssl/certs/deployment.crt" ]]; then
        if ! openssl x509 -in /etc/ssl/certs/deployment.crt -checkend 86400 -noout; then
            log_warn "SSL certificate will expire within 24 hours"
        else
            log_success "SSL certificates are valid"
        fi
    else
        log_warn "No SSL certificates found - using HTTP only"
    fi
}

setup_backup_system() {
    log_info "Configuring and testing backup systems..."
    
    cd "$PROJECT_ROOT"
    
    # Test backup functionality
    if [[ -f "scripts/backup_database.sh" ]]; then
        log_info "Testing database backup functionality..."
        if bash scripts/backup_database.sh --test-only; then
            log_success "Database backup system is functional"
        else
            error_exit "Database backup system test failed"
        fi
    else
        error_exit "Database backup script not found"
    fi
}

setup_monitoring() {
    log_info "Configuring monitoring and alerting systems..."
    
    # Ensure monitoring directories exist
    mkdir -p /var/log/monitoring
    chmod 755 /var/log/monitoring
    
    # Validate monitoring script exists
    if [[ ! -f "$SCRIPT_DIR/../monitoring/deployment-monitoring.py" ]]; then
        error_exit "Deployment monitoring script not found"
    fi
    
    # Test monitoring script
    if python "$SCRIPT_DIR/../monitoring/deployment-monitoring.py" --test-connection; then
        log_success "Monitoring system is configured"
    else
        log_warn "Monitoring system test failed - continuing without monitoring"
    fi
}

configure_logging() {
    log_info "Configuring logging for deployment process..."
    
    # Create log directories
    mkdir -p "${DEPLOY_LOG_DIR:-/var/log/deployment}"
    mkdir -p /var/log/migration
    
    # Set up log rotation
    if command -v logrotate &> /dev/null; then
        cat > /etc/logrotate.d/deployment << EOF
${DEPLOY_LOG_DIR:-/var/log/deployment}/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    copytruncate
}
EOF
        log_success "Log rotation configured"
    else
        log_warn "logrotate not available - manual log management required"
    fi
}

allocate_resources() {
    log_info "Allocating sufficient resources for deployment..."
    
    # Check available disk space (need at least 10GB free)
    local available_space=$(df /var | tail -1 | awk '{print $4}')
    local required_space=10485760  # 10GB in KB
    
    if [[ $available_space -lt $required_space ]]; then
        error_exit "Insufficient disk space. Need at least 10GB free, have $(($available_space/1048576))GB"
    fi
    
    # Check available memory
    local available_memory=$(free -k | grep MemAvailable | awk '{print $2}')
    local required_memory=2097152  # 2GB in KB
    
    if [[ $available_memory -lt $required_memory ]]; then
        log_warn "Low memory available. Recommended at least 2GB, have $(($available_memory/1048576))GB"
    fi
    
    log_success "Resource allocation validated"
}

apply_security_configuration() {
    log_info "Applying security configurations..."
    
    # Ensure secure file permissions on sensitive files
    find "$PROJECT_ROOT" -name "*.env*" -exec chmod 600 {} \;
    find "$PROJECT_ROOT" -name "*.key" -exec chmod 600 {} \;
    
    # Set secure permissions on deployment scripts
    chmod 750 "$SCRIPT_DIR"/*.sh
    chmod 750 "$SCRIPT_DIR"/*.py
    
    log_success "Security configuration applied"
}

apply_performance_tuning() {
    log_info "Applying performance optimisations for deployment..."
    
    # Temporarily increase database connection limits
    cd "$PROJECT_ROOT"
    
    # Apply PostgreSQL tuning for deployment
    docker-compose exec -T db psql -U postgres -c "
        ALTER SYSTEM SET max_connections = 200;
        ALTER SYSTEM SET shared_buffers = '256MB';
        ALTER SYSTEM SET work_mem = '8MB';
        ALTER SYSTEM SET maintenance_work_mem = '64MB';
        SELECT pg_reload_conf();
    " 2>/dev/null || log_warn "Could not apply PostgreSQL tuning"
    
    log_success "Performance tuning applied"
}

main() {
    log_info "Starting environment setup for database normalization deployment"
    log_info "Setup started at: $TIMESTAMP"
    
    # Create log file if it doesn't exist
    mkdir -p "$(dirname "$LOG_FILE")"
    touch "$LOG_FILE"
    
    # Run setup steps
    validate_environment
    install_dependencies
    setup_permissions
    configure_services
    validate_network
    validate_ssl_certificates
    setup_backup_system
    setup_monitoring
    configure_logging
    allocate_resources
    apply_security_configuration
    apply_performance_tuning
    
    log_success "Environment setup completed successfully"
    log_info "Environment is ready for deployment"
    
    # Generate setup report
    cat << EOF

===============================================
ENVIRONMENT SETUP COMPLETE
===============================================
Date: $TIMESTAMP
Project Root: $PROJECT_ROOT
Log File: $LOG_FILE

Next Steps:
1. Review setup log for any warnings
2. Run pre-deployment validation
3. Proceed with deployment when ready

Commands to run next:
  python $SCRIPT_DIR/pre-deployment-validation.py
  bash $SCRIPT_DIR/production-deployment.sh

===============================================
EOF
}

# Handle script interruption
trap 'log_error "Setup interrupted"; exit 1' INT TERM

# Run main function
main "$@"