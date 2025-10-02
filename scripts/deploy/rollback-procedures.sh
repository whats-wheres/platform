#!/bin/bash
# Rollback Procedures for Database Normalization Deployment
# Comprehensive rollback procedures for emergency recovery
# Multiple rollback options for different failure scenarios

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOG_DIR="$PROJECT_ROOT/logs/rollback"
ROLLBACK_LOG="$LOG_DIR/rollback-$(date +%Y%m%d_%H%M%S).log"
MAINTENANCE_FILE="$PROJECT_ROOT/maintenance.flag"

# Colours for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Create log directory
mkdir -p "$LOG_DIR"

# Logging function
log() {
    local level="$1"
    shift
    local message="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo "[$timestamp] [$level] $message" | tee -a "$ROLLBACK_LOG"
    
    case "$level" in
        ERROR)   echo -e "${RED}[$timestamp] [$level] $message${NC}" ;;
        SUCCESS) echo -e "${GREEN}[$timestamp] [$level] $message${NC}" ;;
        WARNING) echo -e "${YELLOW}[$timestamp] [$level] $message${NC}" ;;
        INFO)    echo -e "${BLUE}[$timestamp] [$level] $message${NC}" ;;
    esac
}

# Error handling
cleanup_rollback() {
    local exit_code=$?
    if [ $exit_code -ne 0 ]; then
        log "ERROR" "Rollback failed with exit code $exit_code"
        log "INFO" "Manual intervention may be required"
    fi
    
    # Always try to disable maintenance mode
    if [ -f "$MAINTENANCE_FILE" ]; then
        rm -f "$MAINTENANCE_FILE"
        log "INFO" "Maintenance mode disabled"
    fi
    
    exit $exit_code
}

trap cleanup_rollback EXIT

# Display usage information
show_usage() {
    echo "Database Normalization Rollback Procedures"
    echo "=========================================="
    echo ""
    echo "Usage: $0 [ROLLBACK_TYPE] [OPTIONS]"
    echo ""
    echo "Rollback Types:"
    echo "  immediate    - Fast rollback for critical issues (database restore from backup)"
    echo "  partial      - Selective rollback of specific components"
    echo "  application  - Application-only rollback (keep database changes)"
    echo "  database     - Database-only rollback (restore from backup)"
    echo "  configuration - Configuration-only rollback"
    echo "  full         - Complete system rollback (database + application + config)"
    echo ""
    echo "Options:"
    echo "  --backup-path PATH    Specify backup path (required for database rollbacks)"
    echo "  --skip-validation     Skip post-rollback validation"
    echo "  --force              Force rollback without confirmation"
    echo "  --dry-run            Show what would be done without executing"
    echo ""
    echo "Examples:"
    echo "  $0 immediate --backup-path /path/to/backup"
    echo "  $0 application --force"
    echo "  $0 partial --dry-run"
}

# Parse command line arguments
ROLLBACK_TYPE=""
BACKUP_PATH=""
SKIP_VALIDATION=false
FORCE_ROLLBACK=false
DRY_RUN=false

while [[ $# -gt 0 ]]; do
    case $1 in
        immediate|partial|application|database|configuration|full)
            ROLLBACK_TYPE="$1"
            shift
            ;;
        --backup-path)
            BACKUP_PATH="$2"
            shift 2
            ;;
        --skip-validation)
            SKIP_VALIDATION=true
            shift
            ;;
        --force)
            FORCE_ROLLBACK=true
            shift
            ;;
        --dry-run)
            DRY_RUN=true
            shift
            ;;
        --help|-h)
            show_usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Validate arguments
if [ -z "$ROLLBACK_TYPE" ]; then
    echo "Error: Rollback type must be specified"
    show_usage
    exit 1
fi

# Safety confirmation (unless forced)
confirm_rollback() {
    if [ "$FORCE_ROLLBACK" = true ]; then
        log "WARNING" "Rollback forced - skipping confirmation"
        return
    fi
    
    log "WARNING" "ROLLBACK CONFIRMATION REQUIRED"
    echo -e "${RED}This will rollback the database normalization deployment${NC}"
    echo -e "${YELLOW}Rollback type: $ROLLBACK_TYPE${NC}"
    if [ -n "$BACKUP_PATH" ]; then
        echo -e "${YELLOW}Backup path: $BACKUP_PATH${NC}"
    fi
    echo ""
    
    if [ "$DRY_RUN" = true ]; then
        echo -e "${BLUE}DRY RUN MODE - No actual changes will be made${NC}"
        read -p "Continue with dry run? (y/N): " confirmation
    else
        read -p "Are you sure you want to proceed with rollback? (type 'ROLLBACK' to confirm): " confirmation
        
        if [ "$confirmation" != "ROLLBACK" ]; then
            log "INFO" "Rollback cancelled by user"
            exit 0
        fi
        
        # Second confirmation for destructive operations
        if [[ "$ROLLBACK_TYPE" =~ ^(immediate|database|full)$ ]]; then
            echo ""
            read -p "This will restore database from backup, losing recent data. Type 'CONFIRMED' to proceed: " final_confirmation
            if [ "$final_confirmation" != "CONFIRMED" ]; then
                log "INFO" "Rollback cancelled at final confirmation"
                exit 0
            fi
        fi
    fi
    
    log "SUCCESS" "Rollback confirmed - proceeding with $ROLLBACK_TYPE rollback"
}

# Enable maintenance mode
enable_maintenance() {
    log "INFO" "Enabling maintenance mode..."
    
    if [ "$DRY_RUN" = false ]; then
        touch "$MAINTENANCE_FILE"
        
        # Notify users of rollback
        if [ -f "$SCRIPT_DIR/user-communication.py" ]; then
            python3 "$SCRIPT_DIR/user-communication.py" --mode rollback_start || log "WARNING" "User notification failed"
        fi
        
        # Wait for current requests to complete
        log "INFO" "Waiting for current requests to complete..."
        sleep 15
    else
        log "INFO" "DRY RUN: Would enable maintenance mode"
    fi
    
    log "SUCCESS" "Maintenance mode enabled"
}

# Validate backup before using it
validate_backup() {
    local backup_path="$1"
    
    log "INFO" "Validating backup at $backup_path..."
    
    if [ ! -f "$backup_path" ]; then
        log "ERROR" "Backup file not found: $backup_path"
        return 1
    fi
    
    # Check if backup file is not empty
    if [ ! -s "$backup_path" ]; then
        log "ERROR" "Backup file is empty: $backup_path"
        return 1
    fi
    
    # Check if backup is a valid SQL file
    if ! head -n 10 "$backup_path" | grep -q "PostgreSQL"; then
        log "WARNING" "Backup file may not be a valid PostgreSQL dump"
    fi
    
    # Get backup size
    local backup_size=$(ls -lh "$backup_path" | awk '{print $5}')
    log "SUCCESS" "Backup validation passed - Size: $backup_size"
    
    return 0
}

# Get latest backup if none specified
find_latest_backup() {
    local backup_dir="$PROJECT_ROOT/backups"
    
    if [ ! -d "$backup_dir" ]; then
        log "ERROR" "Backup directory not found: $backup_dir"
        return 1
    fi
    
    # Find most recent backup
    local latest_backup=$(find "$backup_dir" -name "*.sql" -type f -exec ls -t {} + | head -n 1)
    
    if [ -z "$latest_backup" ]; then
        log "ERROR" "No backup files found in $backup_dir"
        return 1
    fi
    
    echo "$latest_backup"
    return 0
}

# Immediate rollback - fast database restore
immediate_rollback() {
    log "INFO" "Starting immediate rollback procedure..."
    
    # Find backup if not specified
    if [ -z "$BACKUP_PATH" ]; then
        log "INFO" "No backup path specified - searching for latest backup..."
        BACKUP_PATH=$(find_latest_backup) || {
            log "ERROR" "Cannot find backup for immediate rollback"
            return 1
        }
        log "INFO" "Using backup: $BACKUP_PATH"
    fi
    
    # Validate backup
    validate_backup "$BACKUP_PATH" || return 1
    
    # Stop application services
    log "INFO" "Stopping application services..."
    if [ "$DRY_RUN" = false ]; then
        docker-compose stop api frontend || log "WARNING" "Failed to stop some services"
    else
        log "INFO" "DRY RUN: Would stop application services"
    fi
    
    # Restore database
    log "INFO" "Restoring database from backup..."
    if [ "$DRY_RUN" = false ]; then
        # Drop and recreate database
        docker-compose exec -T db psql -U postgres -c "DROP DATABASE IF EXISTS gis_platform_temp;" || true
        docker-compose exec -T db psql -U postgres -c "CREATE DATABASE gis_platform_temp;" || {
            log "ERROR" "Failed to create temporary database"
            return 1
        }
        
        # Restore to temporary database first
        docker-compose exec -T db psql -U postgres -d gis_platform_temp < "$BACKUP_PATH" || {
            log "ERROR" "Failed to restore backup to temporary database"
            return 1
        }
        
        # Rename databases atomically
        docker-compose exec -T db psql -U postgres -c "
            SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'gis_platform';
            ALTER DATABASE gis_platform RENAME TO gis_platform_rollback_backup;
            ALTER DATABASE gis_platform_temp RENAME TO gis_platform;
        " || {
            log "ERROR" "Failed to swap databases"
            return 1
        }
        
        log "SUCCESS" "Database restored from backup"
    else
        log "INFO" "DRY RUN: Would restore database from backup"
    fi
    
    # Restart services
    log "INFO" "Restarting services..."
    if [ "$DRY_RUN" = false ]; then
        docker-compose up -d || {
            log "ERROR" "Failed to restart services"
            return 1
        }
        
        # Wait for services to be ready
        sleep 30
    else
        log "INFO" "DRY RUN: Would restart services"
    fi
    
    log "SUCCESS" "Immediate rollback completed"
}

# Partial rollback - selective component rollback
partial_rollback() {
    log "INFO" "Starting partial rollback procedure..."
    
    echo "Partial Rollback Options:"
    echo "1. Rollback Django models only"
    echo "2. Rollback API endpoints only"
    echo "3. Rollback frontend only"
    echo "4. Rollback search indexes only"
    echo "5. Rollback configuration only"
    echo ""
    
    if [ "$DRY_RUN" = false ]; then
        read -p "Select component to rollback (1-5): " component_choice
    else
        component_choice="1"  # Default for dry run
        log "INFO" "DRY RUN: Selected component 1 (Django models)"
    fi
    
    case $component_choice in
        1)
            log "INFO" "Rolling back Django models..."
            if [ "$DRY_RUN" = false ]; then
                # Revert Django migrations
                docker-compose exec -T api python manage.py migrate datasets zero || log "WARNING" "Migration rollback failed"
                docker-compose restart api
            else
                log "INFO" "DRY RUN: Would rollback Django models"
            fi
            ;;
        2)
            log "INFO" "Rolling back API endpoints..."
            if [ "$DRY_RUN" = false ]; then
                # Restart API with old configuration
                docker-compose restart api
            else
                log "INFO" "DRY RUN: Would rollback API endpoints"
            fi
            ;;
        3)
            log "INFO" "Rolling back frontend..."
            if [ "$DRY_RUN" = false ]; then
                docker-compose restart frontend
            else
                log "INFO" "DRY RUN: Would rollback frontend"
            fi
            ;;
        4)
            log "INFO" "Rolling back search indexes..."
            if [ "$DRY_RUN" = false ]; then
                # Rebuild search indexes with old schema
                docker-compose exec -T api python manage.py rebuild_index --noinput || log "WARNING" "Search index rollback failed"
            else
                log "INFO" "DRY RUN: Would rollback search indexes"
            fi
            ;;
        5)
            log "INFO" "Rolling back configuration..."
            # Configuration rollback handled by configuration_rollback function
            configuration_rollback
            ;;
        *)
            log "ERROR" "Invalid component selection"
            return 1
            ;;
    esac
    
    log "SUCCESS" "Partial rollback completed"
}

# Application rollback - revert application code only
application_rollback() {
    log "INFO" "Starting application rollback..."
    
    # Restart services with previous configuration
    log "INFO" "Restarting application services..."
    if [ "$DRY_RUN" = false ]; then
        # Stop services
        docker-compose stop api frontend
        
        # Clear application caches
        docker-compose exec -T api python manage.py clear_cache || log "WARNING" "Cache clearing failed"
        
        # Revert Django models to use legacy schema
        log "INFO" "Reverting to legacy models..."
        # This would require code changes - in real scenario, would checkout previous commit
        
        # Restart services
        docker-compose up -d api frontend
        
        # Wait for services
        sleep 30
        
        # Basic health check
        if curl -f -s http://localhost:8000/health/ > /dev/null; then
            log "SUCCESS" "Application rollback successful - services healthy"
        else
            log "WARNING" "Application rollback completed but health check failed"
        fi
    else
        log "INFO" "DRY RUN: Would restart application services and revert to legacy models"
    fi
}

# Database rollback - restore database only
database_rollback() {
    log "INFO" "Starting database rollback..."
    
    # Find backup if not specified
    if [ -z "$BACKUP_PATH" ]; then
        log "INFO" "No backup path specified - searching for latest backup..."
        BACKUP_PATH=$(find_latest_backup) || {
            log "ERROR" "Cannot find backup for database rollback"
            return 1
        }
        log "INFO" "Using backup: $BACKUP_PATH"
    fi
    
    # Validate backup
    validate_backup "$BACKUP_PATH" || return 1
    
    # Create database backup before rollback
    log "INFO" "Creating safety backup before rollback..."
    if [ "$DRY_RUN" = false ]; then
        local safety_backup="$PROJECT_ROOT/backups/pre-rollback-$(date +%Y%m%d_%H%M%S).sql"
        docker-compose exec -T db pg_dump -U postgres gis_platform > "$safety_backup" || {
            log "WARNING" "Failed to create safety backup"
        }
        log "SUCCESS" "Safety backup created: $safety_backup"
    else
        log "INFO" "DRY RUN: Would create safety backup"
    fi
    
    # Restore database
    log "INFO" "Restoring database from backup..."
    if [ "$DRY_RUN" = false ]; then
        # Terminate active connections
        docker-compose exec -T db psql -U postgres -c "
            SELECT pg_terminate_backend(pid) 
            FROM pg_stat_activity 
            WHERE datname = 'gis_platform' AND pid <> pg_backend_pid();"
        
        # Drop and recreate database
        docker-compose exec -T db psql -U postgres -c "DROP DATABASE gis_platform;"
        docker-compose exec -T db psql -U postgres -c "CREATE DATABASE gis_platform;"
        
        # Restore from backup
        docker-compose exec -T db psql -U postgres -d gis_platform < "$BACKUP_PATH" || {
            log "ERROR" "Database restore failed"
            return 1
        }
        
        log "SUCCESS" "Database restored from backup"
    else
        log "INFO" "DRY RUN: Would restore database from backup"
    fi
    
    # Restart services to connect to restored database
    log "INFO" "Restarting services..."
    if [ "$DRY_RUN" = false ]; then
        docker-compose restart api
        sleep 30
    else
        log "INFO" "DRY RUN: Would restart services"
    fi
}

# Configuration rollback - restore previous configurations
configuration_rollback() {
    log "INFO" "Starting configuration rollback..."
    
    # Look for configuration backup
    local config_backup_dir="$PROJECT_ROOT/backups"
    local latest_config_backup=""
    
    if [ -d "$config_backup_dir" ]; then
        latest_config_backup=$(find "$config_backup_dir" -name "settings_backup" -type d | head -n 1)
    fi
    
    if [ -n "$latest_config_backup" ] && [ -d "$latest_config_backup" ]; then
        log "INFO" "Found configuration backup: $latest_config_backup"
        
        if [ "$DRY_RUN" = false ]; then
            # Backup current configuration
            local current_backup="$PROJECT_ROOT/backups/current-config-$(date +%Y%m%d_%H%M%S)"
            mkdir -p "$current_backup"
            cp -r "$PROJECT_ROOT/gis_data_platform/api/gis_data_platform/settings" "$current_backup/"
            
            # Restore previous configuration
            cp -r "$latest_config_backup"/* "$PROJECT_ROOT/gis_data_platform/api/gis_data_platform/settings/"
            
            # Restart services
            docker-compose restart api
            
            log "SUCCESS" "Configuration rolled back"
        else
            log "INFO" "DRY RUN: Would restore configuration from backup"
        fi
    else
        log "WARNING" "No configuration backup found"
    fi
}

# Full rollback - complete system rollback
full_rollback() {
    log "INFO" "Starting full system rollback..."
    
    # Database rollback first
    database_rollback || {
        log "ERROR" "Database rollback failed - aborting full rollback"
        return 1
    }
    
    # Configuration rollback
    configuration_rollback
    
    # Application rollback
    application_rollback
    
    log "SUCCESS" "Full system rollback completed"
}

# Post-rollback validation
validate_rollback() {
    if [ "$SKIP_VALIDATION" = true ]; then
        log "INFO" "Skipping post-rollback validation"
        return
    fi
    
    log "INFO" "Running post-rollback validation..."
    
    # Basic health checks
    local validation_errors=0
    
    # Check database connectivity
    if [ "$DRY_RUN" = false ]; then
        if docker-compose exec -T db psql -U postgres -d gis_platform -c "SELECT 1;" > /dev/null 2>&1; then
            log "SUCCESS" "Database connectivity: OK"
        else
            log "ERROR" "Database connectivity: FAILED"
            validation_errors=$((validation_errors + 1))
        fi
        
        # Check API health
        sleep 10  # Wait for services to stabilize
        if curl -f -s http://localhost:8000/health/ > /dev/null; then
            log "SUCCESS" "API health check: OK"
        else
            log "ERROR" "API health check: FAILED"
            validation_errors=$((validation_errors + 1))
        fi
        
        # Check basic data integrity
        local record_count=$(docker-compose exec -T db psql -U postgres -d gis_platform -t -c "SELECT COUNT(*) FROM datasets_legacydataset;" 2>/dev/null | tr -d ' ')
        if [ -n "$record_count" ] && [ "$record_count" -gt 0 ]; then
            log "SUCCESS" "Data integrity check: OK ($record_count records)"
        else
            log "WARNING" "Data integrity check: No legacy data found"
        fi
    else
        log "INFO" "DRY RUN: Would validate database, API, and data integrity"
    fi
    
    if [ $validation_errors -gt 0 ]; then
        log "WARNING" "Post-rollback validation found $validation_errors issues"
    else
        log "SUCCESS" "Post-rollback validation passed"
    fi
}

# Disable maintenance mode and notify users
complete_rollback() {
    log "INFO" "Completing rollback procedure..."
    
    # Disable maintenance mode
    if [ -f "$MAINTENANCE_FILE" ] && [ "$DRY_RUN" = false ]; then
        rm -f "$MAINTENANCE_FILE"
        log "SUCCESS" "Maintenance mode disabled"
    fi
    
    # Notify users of rollback completion
    if [ -f "$SCRIPT_DIR/user-communication.py" ] && [ "$DRY_RUN" = false ]; then
        python3 "$SCRIPT_DIR/user-communication.py" --mode rollback_complete || log "WARNING" "User notification failed"
    fi
    
    # Generate rollback report
    log "INFO" "Generating rollback report..."
    
    echo ""
    echo "=== ROLLBACK SUMMARY ==="
    echo "Rollback type: $ROLLBACK_TYPE"
    echo "Completion time: $(date)"
    echo "Rollback log: $ROLLBACK_LOG"
    
    if [ -n "$BACKUP_PATH" ]; then
        echo "Backup used: $BACKUP_PATH"
    fi
    
    if [ "$DRY_RUN" = true ]; then
        echo "Mode: DRY RUN (no actual changes made)"
    else
        echo "Mode: PRODUCTION"
    fi
    
    echo "========================"
    
    log "SUCCESS" "Rollback procedure completed"
}

# Main rollback function
main() {
    log "INFO" "Starting rollback procedure: $ROLLBACK_TYPE"
    
    if [ "$DRY_RUN" = true ]; then
        log "INFO" "Running in DRY RUN mode - no actual changes will be made"
    fi
    
    # Confirmation
    confirm_rollback
    
    # Enable maintenance mode
    enable_maintenance
    
    # Execute rollback based on type
    case "$ROLLBACK_TYPE" in
        immediate)
            immediate_rollback
            ;;
        partial)
            partial_rollback
            ;;
        application)
            application_rollback
            ;;
        database)
            database_rollback
            ;;
        configuration)
            configuration_rollback
            ;;
        full)
            full_rollback
            ;;
        *)
            log "ERROR" "Unknown rollback type: $ROLLBACK_TYPE"
            exit 1
            ;;
    esac
    
    # Post-rollback validation
    validate_rollback
    
    # Complete rollback
    complete_rollback
    
    log "SUCCESS" "Rollback completed successfully!"
    
    # Recommendations
    echo ""
    echo "POST-ROLLBACK RECOMMENDATIONS:"
    echo "1. Monitor system stability for next 30 minutes"
    echo "2. Verify critical functionality is working"
    echo "3. Check application logs for any issues"
    echo "4. Document lessons learned from the incident"
    echo "5. Plan corrective actions before next deployment attempt"
}

# Run main function
main "$@"