#!/bin/bash
# Production Deployment Script for Database Normalization
# Master script for orchestrating the complete production deployment process
# References: docs/database-normalization/sql/normalized-schema.sql, docs/database-normalization/sql/migration-scripts.sql

set -euo pipefail

# Source common deployment functions
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

# Configuration
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOG_DIR="$PROJECT_ROOT/logs/deployment"
DEPLOYMENT_LOG="$LOG_DIR/production-deployment-$(date +%Y%m%d_%H%M%S).log"
MAINTENANCE_FILE="$PROJECT_ROOT/maintenance.flag"

# Colours for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Create log directory
mkdir -p "$LOG_DIR"

# Logging function
log() {
    local level="$1"
    shift
    local message="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo "[$timestamp] [$level] $message" | tee -a "$DEPLOYMENT_LOG"
    
    case "$level" in
        ERROR)   echo -e "${RED}[$timestamp] [$level] $message${NC}" ;;
        SUCCESS) echo -e "${GREEN}[$timestamp] [$level] $message${NC}" ;;
        WARNING) echo -e "${YELLOW}[$timestamp] [$level] $message${NC}" ;;
        INFO)    echo -e "${BLUE}[$timestamp] [$level] $message${NC}" ;;
    esac
}

# Error handling
cleanup() {
    local exit_code=$?
    if [ $exit_code -ne 0 ]; then
        log "ERROR" "Deployment failed with exit code $exit_code"
        log "INFO" "Starting automatic rollback procedure..."
        if [ -f "$SCRIPT_DIR/rollback-procedures.sh" ]; then
            bash "$SCRIPT_DIR/rollback-procedures.sh" || log "ERROR" "Rollback also failed"
        fi
    fi
    
    # Remove maintenance flag if it exists
    if [ -f "$MAINTENANCE_FILE" ]; then
        rm -f "$MAINTENANCE_FILE"
        log "INFO" "Maintenance mode disabled"
    fi
    
    exit $exit_code
}

trap cleanup EXIT

# Safety confirmation
confirm_deployment() {
    log "WARNING" "PRODUCTION DEPLOYMENT CONFIRMATION REQUIRED"
    echo -e "${RED}This will deploy the database normalization to PRODUCTION${NC}"
    echo -e "${YELLOW}This includes:${NC}"
    echo "  - Creating normalized database schema"
    echo "  - Migrating data from legacy wide table"
    echo "  - Deploying updated application code"
    echo "  - Brief maintenance window required"
    echo ""
    read -p "Are you ABSOLUTELY certain you want to proceed? (type 'DEPLOY' to continue): " confirmation
    
    if [ "$confirmation" != "DEPLOY" ]; then
        log "INFO" "Deployment cancelled by user"
        exit 0
    fi
    
    # Second confirmation
    echo ""
    read -p "Final confirmation - this is PRODUCTION. Type 'YES' to proceed: " final_confirmation
    if [ "$final_confirmation" != "YES" ]; then
        log "INFO" "Deployment cancelled at final confirmation"
        exit 0
    fi
    
    log "SUCCESS" "Deployment confirmed - proceeding with production deployment"
}

# Validate environment
validate_environment() {
    log "INFO" "Validating production environment..."
    
    # Check if we're in the right directory
    if [ ! -f "$PROJECT_ROOT/docker-compose.yml" ]; then
        log "ERROR" "Not in project root directory"
        exit 1
    fi
    
    # Check if pre-deployment validation script exists and run it
    if [ -f "$SCRIPT_DIR/pre-deployment-validation.py" ]; then
        log "INFO" "Running pre-deployment validation..."
        python3 "$SCRIPT_DIR/pre-deployment-validation.py" || {
            log "ERROR" "Pre-deployment validation failed"
            exit 1
        }
        log "SUCCESS" "Pre-deployment validation passed"
    else
        log "WARNING" "Pre-deployment validation script not found"
    fi
    
    # Check Docker services are running
    if ! compose_exec ps | grep -q "Up"; then
        log "ERROR" "Docker services are not running"
        exit 1
    fi
    
    log "SUCCESS" "Environment validation completed"
}

# Create comprehensive backup
create_backup() {
    log "INFO" "Creating comprehensive production backup..."
    
    local backup_dir="$PROJECT_ROOT/backups/deployment-$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$backup_dir"
    
    # Database backup
    log "INFO" "Creating database backup..."
    db_exec pg_dump -U "$DB_USER" -d "$DB_NAME" > "$backup_dir/database-backup.sql" || {
        log "ERROR" "Database backup failed"
        exit 1
    }
    
    # Verify backup
    if [ ! -s "$backup_dir/database-backup.sql" ]; then
        log "ERROR" "Database backup file is empty"
        exit 1
    fi
    
    # Configuration backup
    log "INFO" "Backing up configuration files..."
    cp -r "$PROJECT_ROOT/gis_data_platform/api/gis_data_platform/settings" "$backup_dir/settings_backup"
    cp "$PROJECT_ROOT/docker-compose.yml" "$backup_dir/"
    
    # Create backup verification file
    echo "Backup created: $(date)" > "$backup_dir/backup_info.txt"
    echo "Database size: $(wc -l < "$backup_dir/database-backup.sql") lines" >> "$backup_dir/backup_info.txt"
    
    log "SUCCESS" "Backup created successfully at $backup_dir"
    echo "$backup_dir" > "$PROJECT_ROOT/.last_backup_path"
}

# Enable maintenance mode
enable_maintenance_mode() {
    log "INFO" "Enabling maintenance mode..."
    
    # Create maintenance flag file
    touch "$MAINTENANCE_FILE"
    
    # Notify users
    if [ -f "$SCRIPT_DIR/user-communication.py" ]; then
        python3 "$SCRIPT_DIR/user-communication.py" --mode maintenance_start || log "WARNING" "User notification failed"
    fi
    
    # Wait for current requests to complete
    log "INFO" "Waiting for current requests to complete..."
    sleep 30
    
    log "SUCCESS" "Maintenance mode enabled"
}

# Deploy database schema
deploy_database_schema() {
    log "INFO" "Deploying normalized database schema..."
    
    # Check if database migration script exists
    if [ ! -f "$SCRIPT_DIR/database-migration.sql" ]; then
        log "ERROR" "Database migration script not found"
        exit 1
    fi
    
    # Execute database migration
    log "INFO" "Executing database migration..."
    db_exec psql -U "$DB_USER" -d "$DB_NAME" -f - < "$SCRIPT_DIR/database-migration.sql" || {
        log "ERROR" "Database migration failed"
        exit 1
    }
    
    log "SUCCESS" "Database schema deployed successfully"
}

# Deploy application code
deploy_application() {
    log "INFO" "Deploying updated application code..."
    
    # Run Django management command for schema deployment
    if [ -f "$PROJECT_ROOT/gis_data_platform/api/datasets/management/commands/deploy_normalized_schema.py" ]; then
        log "INFO" "Running Django deployment command..."
        api_exec python manage.py deploy_normalized_schema || {
            log "ERROR" "Django deployment command failed"
            exit 1
        }
    fi
    
    # Restart application services
    log "INFO" "Restarting application services..."
    compose_exec restart api || {
        log "ERROR" "Failed to restart API service"
        exit 1
    }
    
    # Wait for services to be healthy
    log "INFO" "Waiting for services to become healthy..."
    sleep 60
    
    # Basic health check
    if ! curl -f -s "$API_BASE_URL/health/" > /dev/null; then
        log "ERROR" "API health check failed"
        exit 1
    fi
    
    log "SUCCESS" "Application deployment completed"
}

# Run post-deployment validation
run_validation() {
    log "INFO" "Running post-deployment validation..."
    
    if [ -f "$SCRIPT_DIR/post-deployment-validation.py" ]; then
        python3 "$SCRIPT_DIR/post-deployment-validation.py" || {
            log "ERROR" "Post-deployment validation failed"
            exit 1
        }
        log "SUCCESS" "Post-deployment validation passed"
    else
        log "WARNING" "Post-deployment validation script not found"
    fi
}

# Disable maintenance mode and go live
go_live() {
    log "INFO" "Disabling maintenance mode and going live..."
    
    # Remove maintenance flag
    rm -f "$MAINTENANCE_FILE"
    
    # Notify users of completion
    if [ -f "$SCRIPT_DIR/user-communication.py" ]; then
        python3 "$SCRIPT_DIR/user-communication.py" --mode deployment_complete || log "WARNING" "User notification failed"
    fi
    
    # Start performance monitoring
    if [ -f "$SCRIPT_DIR/performance-monitoring.py" ]; then
        log "INFO" "Starting performance monitoring..."
        nohup python3 "$SCRIPT_DIR/performance-monitoring.py" > "$LOG_DIR/performance-monitoring.log" 2>&1 &
    fi
    
    log "SUCCESS" "System is now live with normalized schema"
}

# Main deployment function
main() {
    log "INFO" "Starting production deployment of database normalization"
    log "INFO" "Deployment log: $DEPLOYMENT_LOG"
    log "INFO" "Database target: $DB_NAME@$DB_HOST:$DB_PORT (user: $DB_USER)"
    log "INFO" "API base URL: $API_BASE_URL"
    log "INFO" "Compose command: $COMPOSE_CMD"
    
    # Phase 1: Confirmation and validation
    confirm_deployment
    validate_environment
    
    # Phase 2: Backup and preparation
    create_backup
    
    # Phase 3: Maintenance mode
    enable_maintenance_mode
    
    # Phase 4: Database deployment
    deploy_database_schema
    
    # Phase 5: Application deployment
    deploy_application
    
    # Phase 6: Validation
    run_validation
    
    # Phase 7: Go live
    go_live
    
    log "SUCCESS" "Production deployment completed successfully!"
    log "INFO" "Next steps:"
    log "INFO" "1. Monitor system performance for 24-48 hours"
    log "INFO" "2. Run comprehensive tests during business hours"
    log "INFO" "3. After validation period (1-2 weeks), run legacy cleanup script"
    log "INFO" "4. Update monitoring and documentation as needed"
    
    # Generate deployment summary
    echo ""
    echo "=== DEPLOYMENT SUMMARY ==="
    echo "Deployment completed: $(date)"
    echo "Deployment log: $DEPLOYMENT_LOG"
    echo "Backup location: $(cat "$PROJECT_ROOT/.last_backup_path" 2>/dev/null || echo 'Unknown')"
    echo "Performance monitoring: Running in background"
    echo "=========================="
}

# Run main function
main "$@"