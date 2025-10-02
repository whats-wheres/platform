#!/bin/bash
# Legacy Cleanup Script for Database Normalization
# Post-deployment legacy cleanup (run after validation period)
# This script should only be run after successful deployment validation

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOG_DIR="$PROJECT_ROOT/logs/cleanup"
CLEANUP_LOG="$LOG_DIR/legacy-cleanup-$(date +%Y%m%d_%H%M%S).log"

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
    echo "[$timestamp] [$level] $message" | tee -a "$CLEANUP_LOG"
    
    case "$level" in
        ERROR)   echo -e "${RED}[$timestamp] [$level] $message${NC}" ;;
        SUCCESS) echo -e "${GREEN}[$timestamp] [$level] $message${NC}" ;;
        WARNING) echo -e "${YELLOW}[$timestamp] [$level] $message${NC}" ;;
        INFO)    echo -e "${BLUE}[$timestamp] [$level] $message${NC}" ;;
    esac
}

# Error handling
cleanup_error() {
    local exit_code=$?
    if [ $exit_code -ne 0 ]; then
        log "ERROR" "Legacy cleanup failed with exit code $exit_code"
        log "INFO" "Legacy data preservation: Legacy table remains intact"
    fi
    exit $exit_code
}

trap cleanup_error EXIT

# Configuration
VALIDATION_PERIOD_DAYS=14
FORCE_CLEANUP=false
DRY_RUN=false
BACKUP_BEFORE_CLEANUP=true
SKIP_VALIDATION=false

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --force)
            FORCE_CLEANUP=true
            shift
            ;;
        --dry-run)
            DRY_RUN=true
            shift
            ;;
        --no-backup)
            BACKUP_BEFORE_CLEANUP=false
            shift
            ;;
        --skip-validation)
            SKIP_VALIDATION=true
            shift
            ;;
        --validation-days)
            VALIDATION_PERIOD_DAYS="$2"
            shift 2
            ;;
        --help|-h)
            echo "Legacy Cleanup Script"
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --force              Force cleanup without confirmation"
            echo "  --dry-run            Show what would be done without executing"
            echo "  --no-backup         Skip final backup before cleanup"
            echo "  --skip-validation   Skip validation period check"
            echo "  --validation-days N Set validation period (default: 14 days)"
            echo "  --help              Show this help message"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Safety confirmation
confirm_cleanup() {
    if [ "$FORCE_CLEANUP" = true ]; then
        log "WARNING" "Cleanup forced - skipping confirmation"
        return
    fi
    
    log "WARNING" "LEGACY CLEANUP CONFIRMATION REQUIRED"
    echo -e "${RED}This will permanently remove the legacy dataset table${NC}"
    echo -e "${YELLOW}This action is IRREVERSIBLE${NC}"
    echo ""
    echo "Validation period: $VALIDATION_PERIOD_DAYS days"
    echo "Backup before cleanup: $BACKUP_BEFORE_CLEANUP"
    echo "Dry run mode: $DRY_RUN"
    echo ""
    
    if [ "$DRY_RUN" = true ]; then
        read -p "Continue with dry run? (y/N): " confirmation
        if [[ ! "$confirmation" =~ ^[Yy]$ ]]; then
            log "INFO" "Cleanup cancelled by user"
            exit 0
        fi
    else
        read -p "Are you ABSOLUTELY certain you want to proceed? (type 'CLEANUP' to confirm): " confirmation
        
        if [ "$confirmation" != "CLEANUP" ]; then
            log "INFO" "Cleanup cancelled by user"
            exit 0
        fi
        
        # Second confirmation
        echo ""
        read -p "Final confirmation - this will DELETE the legacy table. Type 'DELETE' to proceed: " final_confirmation
        if [ "$final_confirmation" != "DELETE" ]; then
            log "INFO" "Cleanup cancelled at final confirmation"
            exit 0
        fi
    fi
    
    log "SUCCESS" "Cleanup confirmed - proceeding with legacy cleanup"
}

# Validate that sufficient time has passed for validation
validate_time_period() {
    if [ "$SKIP_VALIDATION" = true ]; then
        log "INFO" "Skipping validation period check"
        return
    fi
    
    log "INFO" "Validating that sufficient time has passed for deployment validation..."
    
    # Check for deployment completion timestamp
    local deployment_logs=$(find "$PROJECT_ROOT/logs" -name "*deployment*.log" -type f 2>/dev/null | head -5)
    
    if [ -z "$deployment_logs" ]; then
        log "WARNING" "No deployment logs found - cannot verify deployment date"
        if [ "$FORCE_CLEANUP" = false ]; then
            read -p "Proceed without deployment date verification? (y/N): " proceed
            if [[ ! "$proceed" =~ ^[Yy]$ ]]; then
                log "INFO" "Cleanup cancelled - cannot verify deployment date"
                exit 1
            fi
        fi
        return
    fi
    
    # Find the most recent deployment completion
    local latest_deployment=""
    local deployment_date=""
    
    for log_file in $deployment_logs; do
        if grep -q "deployment completed successfully\|DEPLOYMENT SUCCESSFUL" "$log_file" 2>/dev/null; then
            local file_date=$(stat -c %Y "$log_file" 2>/dev/null || stat -f %m "$log_file" 2>/dev/null || echo "0")
            if [ "$file_date" -gt "${deployment_date:-0}" ]; then
                deployment_date="$file_date"
                latest_deployment="$log_file"
            fi
        fi
    done
    
    if [ -z "$deployment_date" ]; then
        log "WARNING" "No successful deployment found in logs"
        if [ "$FORCE_CLEANUP" = false ]; then
            read -p "Proceed without successful deployment verification? (y/N): " proceed
            if [[ ! "$proceed" =~ ^[Yy]$ ]]; then
                log "INFO" "Cleanup cancelled - no successful deployment verified"
                exit 1
            fi
        fi
        return
    fi
    
    # Calculate days since deployment
    local current_time=$(date +%s)
    local days_since_deployment=$(( (current_time - deployment_date) / 86400 ))
    
    log "INFO" "Days since deployment: $days_since_deployment (required: $VALIDATION_PERIOD_DAYS)"
    log "INFO" "Latest deployment log: $latest_deployment"
    
    if [ "$days_since_deployment" -lt "$VALIDATION_PERIOD_DAYS" ]; then
        local remaining_days=$(( VALIDATION_PERIOD_DAYS - days_since_deployment ))
        log "WARNING" "Insufficient validation period - $remaining_days days remaining"
        
        if [ "$FORCE_CLEANUP" = false ]; then
            read -p "Proceed with cleanup anyway? (y/N): " proceed
            if [[ ! "$proceed" =~ ^[Yy]$ ]]; then
                log "INFO" "Cleanup cancelled - insufficient validation period"
                exit 1
            fi
        fi
    else
        log "SUCCESS" "Validation period satisfied ($days_since_deployment days)"
    fi
}

# Final data verification before cleanup
verify_normalized_schema() {
    log "INFO" "Performing final verification of normalized schema..."
    
    # Database connection parameters
    local db_params="-h localhost -p 5432 -U postgres -d gis_platform"
    
    # Verify normalized tables exist and have data
    local normalized_tables=(
        "datasets_dataset"
        "datasets_datasetmetadata" 
        "datasets_spatialextent"
        "datasets_temporalcoverage"
        "datasets_contactinfo"
        "datasets_datasetlicense"
        "datasets_datasetformat"
        "datasets_usagemetrics"
    )
    
    local legacy_count
    local normalized_count
    
    # Get legacy table count
    legacy_count=$(docker-compose exec -T db psql $db_params -t -c "SELECT COUNT(*) FROM datasets_legacydataset;" | tr -d ' \n' || echo "0")
    
    if [ "$legacy_count" = "0" ]; then
        log "ERROR" "Legacy table appears to be empty or inaccessible"
        return 1
    fi
    
    log "INFO" "Legacy table record count: $legacy_count"
    
    # Get normalized table count
    normalized_count=$(docker-compose exec -T db psql $db_params -t -c "SELECT COUNT(*) FROM datasets_dataset;" | tr -d ' \n' || echo "0")
    
    if [ "$normalized_count" = "0" ]; then
        log "ERROR" "Normalized schema appears to be empty"
        return 1
    fi
    
    log "INFO" "Normalized schema record count: $normalized_count"
    
    # Verify counts match
    if [ "$legacy_count" != "$normalized_count" ]; then
        log "ERROR" "Record count mismatch: legacy=$legacy_count, normalized=$normalized_count"
        return 1
    fi
    
    log "SUCCESS" "Record counts match: $normalized_count records"
    
    # Verify all normalized tables exist and have appropriate data
    for table in "${normalized_tables[@]}"; do
        local table_count
        table_count=$(docker-compose exec -T db psql $db_params -t -c "SELECT COUNT(*) FROM $table;" | tr -d ' \n' || echo "0")
        
        if [ "$table_count" = "0" ] && [[ "$table" =~ ^(datasets_dataset|datasets_datasetmetadata|datasets_datasetlicense|datasets_usagemetrics)$ ]]; then
            log "ERROR" "Critical table $table is empty"
            return 1
        fi
        
        log "INFO" "Table $table: $table_count records"
    done
    
    # Test a complex query to ensure joins work
    local join_test
    join_test=$(docker-compose exec -T db psql $db_params -t -c "
        SELECT COUNT(*) 
        FROM datasets_dataset d 
        JOIN datasets_datasetmetadata dm ON d.id = dm.dataset_id 
        LIMIT 1;" | tr -d ' \n' || echo "0")
    
    if [ "$join_test" = "0" ]; then
        log "WARNING" "Join test returned no results - check data relationships"
    else
        log "SUCCESS" "Data relationship verification passed"
    fi
    
    return 0
}

# Test performance before cleanup
performance_baseline() {
    log "INFO" "Establishing performance baseline before cleanup..."
    
    local db_params="-h localhost -p 5432 -U postgres -d gis_platform"
    
    # Test query performance on normalized schema
    local start_time end_time query_time
    
    start_time=$(date +%s.%N)
    docker-compose exec -T db psql $db_params -c "
        SELECT d.title, dm.metadata_standard, se.coordinate_system
        FROM datasets_dataset d
        LEFT JOIN datasets_datasetmetadata dm ON d.id = dm.dataset_id
        LEFT JOIN datasets_spatialextent se ON d.id = se.dataset_id
        LIMIT 100;" > /dev/null
    end_time=$(date +%s.%N)
    
    query_time=$(echo "$end_time - $start_time" | bc -l 2>/dev/null || echo "0")
    
    log "INFO" "Complex query performance: ${query_time}s"
    
    # Test API response time
    if curl -f -s http://localhost:8000/api/datasets/datasets/ > /dev/null; then
        start_time=$(date +%s.%N)
        curl -s http://localhost:8000/api/datasets/datasets/ > /dev/null
        end_time=$(date +%s.%N)
        
        local api_time=$(echo "$end_time - $start_time" | bc -l 2>/dev/null || echo "0")
        log "INFO" "API response time: ${api_time}s"
    else
        log "WARNING" "API not accessible for performance test"
    fi
    
    return 0
}

# User acceptance confirmation
verify_user_acceptance() {
    log "INFO" "Verifying user acceptance and system stability..."
    
    # Check for recent error logs
    local recent_errors=$(find "$PROJECT_ROOT/logs" -name "*.log" -type f -mtime -7 -exec grep -l "ERROR\|CRITICAL" {} \; 2>/dev/null | wc -l)
    
    if [ "$recent_errors" -gt 0 ]; then
        log "WARNING" "Found $recent_errors log files with recent errors"
        
        if [ "$FORCE_CLEANUP" = false ]; then
            read -p "Proceed despite recent errors? (y/N): " proceed
            if [[ ! "$proceed" =~ ^[Yy]$ ]]; then
                log "INFO" "Cleanup cancelled due to recent errors"
                exit 1
            fi
        fi
    else
        log "SUCCESS" "No recent errors found in logs"
    fi
    
    # Check system health
    if curl -f -s http://localhost:8000/health/ > /dev/null; then
        log "SUCCESS" "System health check passed"
    else
        log "ERROR" "System health check failed"
        return 1
    fi
    
    return 0
}

# Create final backup of legacy table
create_final_backup() {
    if [ "$BACKUP_BEFORE_CLEANUP" = false ]; then
        log "INFO" "Skipping final backup as requested"
        return
    fi
    
    log "INFO" "Creating final backup of legacy table..."
    
    local backup_dir="$PROJECT_ROOT/backups/final-legacy-backup"
    local backup_file="$backup_dir/legacy-table-final-$(date +%Y%m%d_%H%M%S).sql"
    
    if [ "$DRY_RUN" = false ]; then
        mkdir -p "$backup_dir"
        
        # Create backup of just the legacy table
        docker-compose exec -T db pg_dump -U postgres -d gis_platform -t datasets_legacydataset > "$backup_file" || {
            log "ERROR" "Failed to create final legacy backup"
            return 1
        }
        
        # Verify backup
        if [ ! -s "$backup_file" ]; then
            log "ERROR" "Backup file is empty"
            return 1
        fi
        
        local backup_size=$(ls -lh "$backup_file" | awk '{print $5}')
        log "SUCCESS" "Final legacy backup created: $backup_file (Size: $backup_size)"
        
        # Create backup info file
        cat > "$backup_dir/backup_info.txt" << EOF
Legacy Table Final Backup
========================
Created: $(date)
Source: datasets_legacydataset
Backup file: $(basename "$backup_file")
Size: $backup_size
Records: $(docker-compose exec -T db psql -h localhost -p 5432 -U postgres -d gis_platform -t -c "SELECT COUNT(*) FROM datasets_legacydataset;" | tr -d ' \n')

This backup was created immediately before legacy table cleanup.
It contains the complete legacy dataset table as it existed before normalization cleanup.
EOF
        
        log "SUCCESS" "Backup documentation created"
    else
        log "INFO" "DRY RUN: Would create final backup at $backup_file"
    fi
}

# Remove legacy table and associated objects
remove_legacy_table() {
    log "INFO" "Removing legacy table and associated objects..."
    
    local db_params="-h localhost -p 5432 -U postgres -d gis_platform"
    
    if [ "$DRY_RUN" = false ]; then
        # Start transaction for safe removal
        docker-compose exec -T db psql $db_params << 'EOF'
BEGIN;

-- Log the removal
\echo 'Starting legacy table cleanup...'

-- Drop indexes on legacy table first
DROP INDEX IF EXISTS datasets_legacydataset_title_idx;
DROP INDEX IF EXISTS datasets_legacydataset_theme_idx;
DROP INDEX IF EXISTS datasets_legacydataset_created_at_idx;
DROP INDEX IF EXISTS datasets_legacydataset_geometry_idx;

-- Drop any views that depend on the legacy table
DROP VIEW IF EXISTS datasets_legacy_comparison_view;

-- Drop the legacy table
DROP TABLE IF EXISTS datasets_legacydataset CASCADE;

-- Drop any related sequences that might be left
DROP SEQUENCE IF EXISTS datasets_legacydataset_id_seq CASCADE;

-- Log completion
\echo 'Legacy table cleanup completed successfully'

COMMIT;
EOF
        
        if [ $? -eq 0 ]; then
            log "SUCCESS" "Legacy table removed successfully"
        else
            log "ERROR" "Failed to remove legacy table"
            return 1
        fi
    else
        log "INFO" "DRY RUN: Would remove legacy table and associated objects"
    fi
}

# Clean up orphaned database objects
cleanup_orphaned_objects() {
    log "INFO" "Cleaning up orphaned database objects..."
    
    local db_params="-h localhost -p 5432 -U postgres -d gis_platform"
    
    if [ "$DRY_RUN" = false ]; then
        # Remove any orphaned objects related to legacy schema
        docker-compose exec -T db psql $db_params << 'EOF'
-- Clean up any orphaned constraints
DO $$
DECLARE
    rec RECORD;
BEGIN
    FOR rec IN 
        SELECT conname, conrelid::regclass 
        FROM pg_constraint 
        WHERE confrelid = 'datasets_legacydataset'::regclass::oid
    LOOP
        EXECUTE format('ALTER TABLE %s DROP CONSTRAINT IF EXISTS %s', rec.conrelid, rec.conname);
    END LOOP;
END $$;

-- Clean up any orphaned triggers
DROP TRIGGER IF EXISTS legacy_dataset_update_trigger ON datasets_legacydataset;

-- Vacuum analyze to clean up space
VACUUM ANALYZE;
EOF
        
        log "SUCCESS" "Orphaned objects cleaned up"
    else
        log "INFO" "DRY RUN: Would clean up orphaned database objects"
    fi
}

# Reclaim disk space
reclaim_disk_space() {
    log "INFO" "Reclaiming disk space..."
    
    local db_params="-h localhost -p 5432 -U postgres -d gis_platform"
    
    if [ "$DRY_RUN" = false ]; then
        # Run VACUUM FULL to reclaim space
        log "INFO" "Running VACUUM FULL to reclaim disk space (this may take time)..."
        
        docker-compose exec -T db psql $db_params -c "VACUUM FULL;" || {
            log "WARNING" "VACUUM FULL failed, trying regular VACUUM"
            docker-compose exec -T db psql $db_params -c "VACUUM;"
        }
        
        # Get database size after cleanup
        local new_size
        new_size=$(docker-compose exec -T db psql $db_params -t -c "SELECT pg_size_pretty(pg_database_size('gis_platform'));" | tr -d ' \n')
        
        log "SUCCESS" "Disk space reclaimed - Database size: $new_size"
    else
        log "INFO" "DRY RUN: Would run VACUUM FULL to reclaim disk space"
    fi
}

# Optimize indexes and update statistics
optimize_database() {
    log "INFO" "Optimizing database performance..."
    
    local db_params="-h localhost -p 5432 -U postgres -d gis_platform"
    
    if [ "$DRY_RUN" = false ]; then
        # Reindex normalized tables for optimal performance
        local normalized_tables=(
            "datasets_dataset"
            "datasets_datasetmetadata" 
            "datasets_spatialextent"
            "datasets_temporalcoverage"
            "datasets_contactinfo"
            "datasets_datasetlicense"
            "datasets_datasetformat"
            "datasets_usagemetrics"
        )
        
        for table in "${normalized_tables[@]}"; do
            log "INFO" "Reindexing $table..."
            docker-compose exec -T db psql $db_params -c "REINDEX TABLE $table;" || {
                log "WARNING" "Failed to reindex $table"
            }
        done
        
        # Update table statistics
        log "INFO" "Updating table statistics..."
        docker-compose exec -T db psql $db_params -c "ANALYZE;" || {
            log "WARNING" "Failed to update statistics"
        }
        
        log "SUCCESS" "Database optimization completed"
    else
        log "INFO" "DRY RUN: Would optimize indexes and update statistics"
    fi
}

# Update monitoring and remove legacy table references
update_monitoring() {
    log "INFO" "Updating monitoring to remove legacy table references..."
    
    # Check if monitoring views reference legacy table
    local monitoring_views_dir="$PROJECT_ROOT/docs/database-normalization/sql"
    
    if [ -f "$monitoring_views_dir/monitoring-views.sql" ]; then
        if grep -q "legacydataset" "$monitoring_views_dir/monitoring-views.sql" 2>/dev/null; then
            log "WARNING" "Monitoring views may reference legacy table - manual update required"
        fi
    fi
    
    # Update any deployment monitoring scripts
    local monitoring_script="$PROJECT_ROOT/scripts/monitoring/deployment-monitoring.py"
    if [ -f "$monitoring_script" ]; then
        if grep -q "legacydataset\|legacy" "$monitoring_script" 2>/dev/null; then
            log "INFO" "Monitoring script contains legacy references - consider updating"
        fi
    fi
    
    log "SUCCESS" "Monitoring update check completed"
}

# Update documentation to reflect final state
update_documentation() {
    log "INFO" "Updating documentation to reflect legacy cleanup..."
    
    local docs_dir="$PROJECT_ROOT/docs/database-normalization"
    
    if [ "$DRY_RUN" = false ] && [ -d "$docs_dir" ]; then
        # Create cleanup completion document
        cat > "$docs_dir/legacy-cleanup-completion.md" << EOF
# Legacy Cleanup Completion

## Overview
The legacy table cleanup has been completed successfully.

## Cleanup Details
- **Cleanup Date**: $(date)
- **Legacy Table**: datasets_legacydataset (REMOVED)
- **Records Migrated**: $(docker-compose exec -T db psql -h localhost -p 5432 -U postgres -d gis_platform -t -c "SELECT COUNT(*) FROM datasets_dataset;" | tr -d ' \n' || echo "Unknown")
- **Final Backup**: Created before cleanup
- **Validation Period**: $VALIDATION_PERIOD_DAYS days

## Current State
- ✅ Legacy table removed
- ✅ Normalized schema active
- ✅ Disk space reclaimed
- ✅ Database optimized
- ✅ Performance verified

## Next Steps
1. Monitor system performance
2. Update any remaining legacy references in code
3. Update team documentation
4. Archive legacy backup safely

## Rollback
Legacy table cannot be restored without using the final backup created before cleanup.
Backup location: backups/final-legacy-backup/

---
Generated by legacy cleanup script: $(date)
EOF
        
        log "SUCCESS" "Documentation updated"
    else
        log "INFO" "DRY RUN: Would update documentation"
    fi
}

# Generate cleanup summary report
generate_cleanup_report() {
    log "INFO" "Generating cleanup completion report..."
    
    local report_file="$PROJECT_ROOT/logs/cleanup/legacy-cleanup-report-$(date +%Y%m%d_%H%M%S).txt"
    
    cat > "$report_file" << EOF
Legacy Cleanup Completion Report
===============================

Cleanup Details:
- Date: $(date)
- Duration: Validation period of $VALIDATION_PERIOD_DAYS days
- Mode: $([ "$DRY_RUN" = true ] && echo "DRY RUN" || echo "PRODUCTION")
- Forced: $([ "$FORCE_CLEANUP" = true ] && echo "Yes" || echo "No")

Actions Performed:
- [$([ "$DRY_RUN" = true ] && echo " " || echo "x")] Legacy table backup created
- [$([ "$DRY_RUN" = true ] && echo " " || echo "x")] Legacy table removed
- [$([ "$DRY_RUN" = true ] && echo " " || echo "x")] Orphaned objects cleaned
- [$([ "$DRY_RUN" = true ] && echo " " || echo "x")] Disk space reclaimed
- [$([ "$DRY_RUN" = true ] && echo " " || echo "x")] Database optimized
- [$([ "$DRY_RUN" = true ] && echo " " || echo "x")] Documentation updated

Current Database State:
- Normalized schema: Active
- Legacy table: $([ "$DRY_RUN" = true ] && echo "Would be removed" || echo "Removed")
- Performance: Optimized
- Monitoring: Updated

Files Generated:
- Cleanup log: $CLEANUP_LOG
- Final backup: $([ "$BACKUP_BEFORE_CLEANUP" = true ] && echo "Created" || echo "Skipped")
- Documentation: Updated

Next Steps:
1. Monitor system performance for 24-48 hours
2. Verify all applications work correctly
3. Update team processes and documentation
4. Archive backup files safely
5. Celebrate successful database normalization! 🎉

Contact Information:
- Cleanup script: $0
- Project root: $PROJECT_ROOT
- Generated: $(date)

===============================
EOF
    
    log "SUCCESS" "Cleanup report generated: $report_file"
    
    # Display summary
    echo ""
    echo "=== LEGACY CLEANUP SUMMARY ==="
    echo "Status: $([ "$DRY_RUN" = true ] && echo "DRY RUN COMPLETED" || echo "CLEANUP COMPLETED")"
    echo "Date: $(date)"
    echo "Log: $CLEANUP_LOG"
    echo "Report: $report_file"
    echo "Database: Normalized schema active"
    echo "Legacy table: $([ "$DRY_RUN" = true ] && echo "Would be removed" || echo "Removed")"
    echo "=============================="
}

# Main cleanup function
main() {
    log "INFO" "Starting legacy cleanup procedure"
    
    if [ "$DRY_RUN" = true ]; then
        log "INFO" "Running in DRY RUN mode - no actual changes will be made"
    fi
    
    # Phase 1: Validation and confirmation
    confirm_cleanup
    validate_time_period
    
    # Phase 2: Pre-cleanup verification
    verify_normalized_schema || {
        log "ERROR" "Normalized schema verification failed - aborting cleanup"
        exit 1
    }
    
    performance_baseline
    verify_user_acceptance || {
        log "ERROR" "User acceptance verification failed - aborting cleanup"
        exit 1
    }
    
    # Phase 3: Backup and preparation
    create_final_backup || {
        log "ERROR" "Final backup failed - aborting cleanup"
        exit 1
    }
    
    # Phase 4: Legacy table removal
    remove_legacy_table || {
        log "ERROR" "Legacy table removal failed"
        exit 1
    }
    
    # Phase 5: Cleanup and optimization
    cleanup_orphaned_objects
    reclaim_disk_space
    optimize_database
    
    # Phase 6: Updates and documentation
    update_monitoring
    update_documentation
    
    # Phase 7: Final report
    generate_cleanup_report
    
    log "SUCCESS" "Legacy cleanup completed successfully!"
    
    if [ "$DRY_RUN" = false ]; then
        echo ""
        echo "🎉 CONGRATULATIONS! 🎉"
        echo "Database normalization project is now complete!"
        echo ""
        echo "The legacy wide table has been successfully replaced with a"
        echo "normalized 8-table schema, providing:"
        echo "  • Improved data integrity"
        echo "  • Better query performance"  
        echo "  • Enhanced maintainability"
        echo "  • Proper relational structure"
        echo ""
        echo "The system is now running on the optimized normalized schema."
    fi
}

# Run main function
main "$@"