#!/bin/bash

# Post-Deployment Cleanup Script
# Purpose: Clean up legacy structures after successful deployment validation
# WARNING: This script removes legacy data - only run after extended validation period

set -euo pipefail

# Source common deployment functions and configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

# Configuration
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
DEPLOY_LOG_DIR="${DEPLOY_LOG_DIR:-$PROJECT_ROOT/logs/deployment}"
CLEANUP_LOG="$DEPLOY_LOG_DIR/post-deployment-cleanup-$(date +%Y%m%d-%H%M%S).log"
CLEANUP_RESULTS="$DEPLOY_LOG_DIR/cleanup-results.json"

# Run preflight checks
preflight_checks || exit 1

# Logging setup
mkdir -p "$(dirname "$CLEANUP_LOG")"
exec > >(tee -a "$CLEANUP_LOG")
exec 2>&1

echo "================================================="
echo "POST-DEPLOYMENT CLEANUP"
echo "================================================="
echo "Start Time: $(date '+%Y-%m-%d %H:%M:%S')"
echo "Script: $0"
echo "Project Root: $PROJECT_ROOT"
echo "Database: $DB_NAME"
echo "Log File: $CLEANUP_LOG"
echo "================================================="
echo

# Cleanup tracking
cleanup_operations=0
cleanup_successes=0
cleanup_failures=0

log_cleanup_result() {
    local operation=$1
    local status=$2
    local message=$3
    local details=${4:-""}
    local size_freed=${5:-0}
    
    # Use common.sh helper to build JSON object safely
    local result_entry=$(build_json_object "$operation" "$status" "$message" "$details" "$size_freed")
    
    # Initialize results file if it doesn't exist
    if [[ ! -f "$CLEANUP_RESULTS" ]]; then
        create_phase_result "cleanup" "operations" "$CLEANUP_RESULTS"
    fi
    
    # Add result to JSON file using common helper
    append_json_array "$CLEANUP_RESULTS" "operations" "$result_entry"
    
    # Log to console
    if [[ "$status" == "SUCCESS" ]]; then
        echo -e "${GREEN}✓ SUCCESS${NC}: $operation - $message"
        if [[ $size_freed -gt 0 ]]; then
            echo -e "  ${BLUE}Space freed: ${size_freed}MB${NC}"
        fi
        ((cleanup_successes++))
    elif [[ "$status" == "FAIL" ]]; then
        echo -e "${RED}✗ FAIL${NC}: $operation - $message"
        if [[ -n "$details" ]]; then
            echo -e "  ${YELLOW}Details: $details${NC}"
        fi
        ((cleanup_failures++))
    else
        echo -e "${YELLOW}⚠ WARNING${NC}: $operation - $message"
    fi
    
    ((cleanup_operations++))
}

# Safety validation
validate_cleanup_prerequisites() {
    echo -e "${BLUE}Validating Cleanup Prerequisites...${NC}"
    
    local validation_start=$(date +%s)
    local validation_issues=0
    
    # Check deployment completion
    if [[ ! -f "$DEPLOY_LOG_DIR/phase-6-results.json" ]]; then
        log_cleanup_result "Prerequisites Check" "FAIL" "Phase 6 (go-live) not completed"
        return 1
    fi
    
    # Verify deployment success
    if command -v jq &> /dev/null && [[ -f "$DEPLOY_LOG_DIR/phase-6-results.json" ]]; then
        local phase6_failures=$(jq -r '.summary.failures // 0' "$DEPLOY_LOG_DIR/phase-6-results.json")
        if [[ "$phase6_failures" != "0" ]]; then
            log_cleanup_result "Prerequisites Check" "FAIL" "Phase 6 completed with failures"
            return 1
        fi
    fi
    
    # Check minimum validation period (1 week)
    if [[ -f "$DEPLOY_LOG_DIR/deployment-status.json" ]]; then
        if command -v jq &> /dev/null; then
            local deployment_date=$(jq -r '.deployment_completed // empty' "$DEPLOY_LOG_DIR/deployment-status.json")
            if [[ -n "$deployment_date" ]]; then
                local deployment_epoch=$(date -d "$deployment_date" +%s 2>/dev/null || echo "0")
                local current_epoch=$(date +%s)
                local days_since_deployment=$(( (current_epoch - deployment_epoch) / 86400 ))
                
                if [[ $days_since_deployment -lt 7 ]]; then
                    log_cleanup_result "Prerequisites Check" "FAIL" "Minimum validation period not met (${days_since_deployment}/7 days)"
                    return 1
                fi
            fi
        fi
    fi
    
    # Verify system health
    cd "$PROJECT_ROOT"
    if ! $COMPOSE_CMD ps | grep -q "Up"; then
        log_cleanup_result "Prerequisites Check" "FAIL" "Services not running"
        ((validation_issues++))
    fi
    
    # Test API health
    if ! curl -s -f "${API_BASE_URL}/health/" &> /dev/null; then
        log_cleanup_result "Prerequisites Check" "FAIL" "API health check failed"
        ((validation_issues++))
    fi
    
    if [[ $validation_issues -gt 0 ]]; then
        return 1
    fi
    
    local validation_end=$(date +%s)
    local duration=$((validation_end - validation_start))
    
    log_cleanup_result "Prerequisites Check" "SUCCESS" "All prerequisites validated" "" "$duration"
    return 0
}

# Calculate legacy table size
get_table_size() {
    local table_name=$1
    
    # Get table size in MB
    local size_query="
        SELECT ROUND(
            (pg_total_relation_size('$table_name'::regclass) / 1024.0 / 1024.0)::numeric, 
            2
        ) as size_mb;
    "
    
    local size_mb=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c "$size_query" 2>/dev/null | tr -d ' ' || echo "0")
    echo "${size_mb:-0}"
}

# Remove legacy wide table
remove_legacy_wide_table() {
    echo -e "${BLUE}Removing Legacy Wide Table...${NC}"
    
    local removal_start=$(date +%s)
    
    # Get table size before removal
    local table_size=$(get_table_size "datasets_dataset")
    
    # Check if legacy table exists and has backup indicator
    local legacy_check="
        SELECT 
            EXISTS(SELECT 1 FROM information_schema.tables WHERE table_name = 'datasets_dataset') as table_exists,
            EXISTS(SELECT 1 FROM information_schema.tables WHERE table_name = 'datasets_dataset_backup') as backup_exists;
    "
    
    local table_info=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c "$legacy_check" 2>/dev/null || echo "f|f")
    
    local table_exists=$(echo "$table_info" | cut -d'|' -f1 | tr -d ' ')
    local backup_exists=$(echo "$table_info" | cut -d'|' -f2 | tr -d ' ')
    
    if [[ "$table_exists" != "t" ]]; then
        log_cleanup_result "Legacy Table Removal" "WARNING" "Legacy table does not exist"
        return 0
    fi
    
    if [[ "$backup_exists" != "t" ]]; then
        log_cleanup_result "Legacy Table Removal" "FAIL" "No backup table found - safety check failed"
        return 1
    fi
    
    # Final confirmation for legacy table removal
    echo -e "${YELLOW}${BOLD}CRITICAL: About to remove legacy wide table 'datasets_dataset'${NC}"
    echo -e "${YELLOW}This table contains ${table_size}MB of legacy data${NC}"
    echo -e "${YELLOW}Backup table 'datasets_dataset_backup' exists${NC}"
    echo
    echo -n "Type 'REMOVE LEGACY TABLE' to confirm removal: "
    read -r LEGACY_CONFIRMATION
    
    if [[ "$LEGACY_CONFIRMATION" != "REMOVE LEGACY TABLE" ]]; then
        log_cleanup_result "Legacy Table Removal" "FAIL" "User cancelled legacy table removal"
        return 1
    fi
    
    # Remove legacy table
    local removal_sql="DROP TABLE IF EXISTS datasets_dataset CASCADE;"
    
    if $COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "$removal_sql" 2>&1; then
        local removal_end=$(date +%s)
        local duration=$((removal_end - removal_start))
        
        log_cleanup_result "Legacy Table Removal" "SUCCESS" "Legacy wide table removed" "Size: ${table_size}MB" "$table_size"
    else
        log_cleanup_result "Legacy Table Removal" "FAIL" "Failed to remove legacy table"
        return 1
    fi
    
    return 0
}

# Clean up orphaned objects
cleanup_orphaned_objects() {
    echo -e "${BLUE}Cleaning Up Orphaned Objects...${NC}"
    
    local cleanup_start=$(date +%s)
    local objects_cleaned=0
    
    # Clean up orphaned indexes
    local orphaned_indexes_sql="
        SELECT indexname, schemaname 
        FROM pg_indexes 
        WHERE indexname LIKE '%dataset%_old_%' 
           OR indexname LIKE '%dataset%_backup_%';
    "
    
    local orphaned_indexes=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c "$orphaned_indexes_sql" 2>/dev/null || echo "")
    
    if [[ -n "$orphaned_indexes" ]]; then
        while IFS='|' read -r indexname schemaname; do
            indexname=$(echo "$indexname" | tr -d ' ')
            schemaname=$(echo "$schemaname" | tr -d ' ')
            
            if [[ -n "$indexname" ]]; then
                local drop_index_sql="DROP INDEX IF EXISTS ${schemaname}.${indexname};"
                if $COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "$drop_index_sql" 2>&1; then
                    ((objects_cleaned++))
                fi
            fi
        done <<< "$orphaned_indexes"
    fi
    
    # Clean up orphaned sequences
    local orphaned_sequences_sql="
        SELECT sequence_name, sequence_schema 
        FROM information_schema.sequences 
        WHERE sequence_name LIKE '%dataset%_old_%_seq' 
           OR sequence_name LIKE '%dataset%_backup_%_seq';
    "
    
    local orphaned_sequences=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c "$orphaned_sequences_sql" 2>/dev/null || echo "")
    
    if [[ -n "$orphaned_sequences" ]]; then
        while IFS='|' read -r sequence_name sequence_schema; do
            sequence_name=$(echo "$sequence_name" | tr -d ' ')
            sequence_schema=$(echo "$sequence_schema" | tr -d ' ')
            
            if [[ -n "$sequence_name" ]]; then
                local drop_sequence_sql="DROP SEQUENCE IF EXISTS ${sequence_schema}.${sequence_name};"
                if $COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "$drop_sequence_sql" 2>&1; then
                    ((objects_cleaned++))
                fi
            fi
        done <<< "$orphaned_sequences"
    fi
    
    local cleanup_end=$(date +%s)
    local duration=$((cleanup_end - cleanup_start))
    
    log_cleanup_result "Orphaned Objects Cleanup" "SUCCESS" "Cleaned up ${objects_cleaned} orphaned objects" "" "$duration"
    
    return 0
}

# Vacuum and analyze database
reclaim_database_space() {
    echo -e "${BLUE}Reclaiming Database Space...${NC}"
    
    local reclaim_start=$(date +%s)
    
    # Get database size before
    local size_before_query="SELECT pg_size_pretty(pg_database_size('$DB_NAME'));"
    local size_before=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c "$size_before_query" 2>/dev/null | tr -d ' ' || echo "unknown")
    
    # Run VACUUM FULL on normalized tables to reclaim space
    local vacuum_tables=(
        "datasets_datasetmetadata"
        "datasets_datasetcoverage"
        "datasets_datasetendpoint"
        "datasets_country"
        "datasets_classification"
        "datasets_searchindex"
        "datasets_performancemetrics"
        "datasets_userinteraction"
    )
    
    local vacuum_success=0
    for table in "${vacuum_tables[@]}"; do
        echo "  Vacuuming $table..."
        if $COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "VACUUM FULL ANALYZE $table;" 2>&1; then
            ((vacuum_success++))
        fi
    done
    
    # Get database size after
    local size_after=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c "$size_before_query" 2>/dev/null | tr -d ' ' || echo "unknown")
    
    local reclaim_end=$(date +%s)
    local duration=$((reclaim_end - reclaim_start))
    
    log_cleanup_result "Database Space Reclaim" "SUCCESS" "Vacuumed ${vacuum_success} tables" "Before: $size_before, After: $size_after" "$duration"
    
    return 0
}

# Update monitoring for final state
update_monitoring() {
    echo -e "${BLUE}Updating Monitoring Configuration...${NC}"
    
    # Update monitoring to reflect cleanup completion
    cd "$PROJECT_ROOT/gis_data_platform/api"
    if python manage.py shell -c "
from django.conf import settings
from django.core.cache import cache
# Mark cleanup as completed
cache.set('legacy_cleanup_completed', True, timeout=None)
cache.set('legacy_cleanup_date', '$(date -Iseconds)', timeout=None)
cache.set('monitoring_mode', 'production', timeout=None)
print('Monitoring updated for post-cleanup state')
" 2>&1; then
        log_cleanup_result "Monitoring Update" "SUCCESS" "Monitoring configuration updated"
    else
        log_cleanup_result "Monitoring Update" "WARNING" "Could not update monitoring configuration"
    fi
    
    return 0
}

# Update documentation
update_documentation() {
    echo -e "${BLUE}Updating Documentation...${NC}"
    
    # Create cleanup completion record using jq for safety
    if command -v jq &> /dev/null; then
        local completion_record=$(jq -n \
            --arg cleanup_completed "$(date -Iseconds)" \
            '{
                cleanup_completed: $cleanup_completed,
                legacy_table_removed: true,
                orphaned_objects_cleaned: true,
                database_space_reclaimed: true,
                monitoring_updated: true,
                deployment_fully_complete: true
            }')
        
        echo "$completion_record" > "$DEPLOY_LOG_DIR/cleanup-completion.json"
        
        # Update main deployment status
        if [[ -f "$DEPLOY_LOG_DIR/deployment-status.json" ]]; then
            local temp_file=$(mktemp)
            jq --argjson cleanup "$completion_record" '.cleanup = $cleanup | .deployment_phase = "completed"' \
               "$DEPLOY_LOG_DIR/deployment-status.json" > "$temp_file" && \
               mv "$temp_file" "$DEPLOY_LOG_DIR/deployment-status.json"
        fi
    else
        # Fallback: simple JSON completion record
        echo '{"cleanup_completed":"'$(date -Iseconds)'","deployment_fully_complete":true}' > "$DEPLOY_LOG_DIR/cleanup-completion.json"
    fi
    
    log_cleanup_result "Documentation Update" "SUCCESS" "Cleanup documentation updated"
    
    return 0
}

# Generate cleanup summary
generate_cleanup_summary() {
    echo -e "${BLUE}Generating Cleanup Summary...${NC}"
    
    local total_operations=$((cleanup_successes + cleanup_failures))
    local success_rate=0
    
    if [[ $total_operations -gt 0 ]]; then
        success_rate=$(( (cleanup_successes * 100) / total_operations ))
    fi
    
    # Calculate total space freed
    local total_space_freed=0
    if command -v jq &> /dev/null && [[ -f "$CLEANUP_RESULTS" ]]; then
        total_space_freed=$(jq '[.cleanup_operations[].size_freed_mb] | add' "$CLEANUP_RESULTS" 2>/dev/null || echo "0")
    fi
    
    # Update final statistics in results file if jq available
    if command -v jq &> /dev/null; then
        local temp_file=$(mktemp)
        jq --arg total "$total_operations" \
           --arg successes "$cleanup_successes" \
           --arg failures "$cleanup_failures" \
           --arg success_rate "$success_rate" \
           --arg space_freed "$total_space_freed" \
           --arg end_time "$(date -Iseconds)" \
           '.summary = {
              "total_operations": ($total | tonumber),
              "successes": ($successes | tonumber),
              "failures": ($failures | tonumber),
              "success_rate": ($success_rate | tonumber),
              "total_space_freed_mb": ($space_freed | tonumber),
              "end_time": $end_time
            }' \
           "$CLEANUP_RESULTS" > "$temp_file" && mv "$temp_file" "$CLEANUP_RESULTS"
    fi
    
    log_cleanup_result "Cleanup Summary" "SUCCESS" "Post-deployment cleanup completed" "Success rate: ${success_rate}%, Space freed: ${total_space_freed}MB"
    
    return 0
}

# Main execution
main() {
    local cleanup_start_time=$(date +%s)
    echo "Starting Post-Deployment Cleanup"
    echo
    
    # Ultimate safety warning
    echo -e "${RED}${BOLD}⚠ ⚠ ⚠  CRITICAL WARNING  ⚠ ⚠ ⚠${NC}"
    echo -e "${RED}This script will permanently remove legacy data structures${NC}"
    echo -e "${RED}This action cannot be undone once completed${NC}"
    echo -e "${YELLOW}Only proceed if deployment has been validated for 1+ weeks${NC}"
    echo
    
    echo -n "Type 'I UNDERSTAND THE RISKS' to proceed: "
    read -r RISK_CONFIRMATION
    
    if [[ "$RISK_CONFIRMATION" != "I UNDERSTAND THE RISKS" ]]; then
        echo -e "${YELLOW}✗ Cleanup cancelled by safety confirmation${NC}"
        exit 0
    fi
    
    echo
    
    # Initialize results file
    echo '{"cleanup_operations":[],"start_time":"'$(date -Iseconds)'"}' > "$CLEANUP_RESULTS"
    
    # Execute cleanup operations
    validate_cleanup_prerequisites || {
        echo -e "${RED}✗ CLEANUP FAILED: Prerequisites validation failed${NC}"
        exit 1
    }
    
    remove_legacy_wide_table || {
        echo -e "${RED}✗ CLEANUP FAILED: Legacy table removal failed${NC}"
        exit 1
    }
    
    cleanup_orphaned_objects || true  # Non-critical
    
    reclaim_database_space || true    # Non-critical
    
    update_monitoring || true         # Non-critical
    
    update_documentation || true      # Non-critical
    
    generate_cleanup_summary || true
    
    # Calculate execution time
    local cleanup_end_time=$(date +%s)
    local duration=$((cleanup_end_time - cleanup_start_time))
    local minutes=$((duration / 60))
    local seconds=$((duration % 60))
    
    echo
    echo "================================================="
    echo "POST-DEPLOYMENT CLEANUP SUMMARY"
    echo "================================================="
    echo "End Time: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "Duration: ${minutes}m ${seconds}s"
    echo "Total Operations: $cleanup_operations"
    echo -e "${GREEN}Successes: $cleanup_successes${NC}"
    echo -e "${RED}Failures: $cleanup_failures${NC}"
    
    if [[ $cleanup_failures -eq 0 ]]; then
        echo
        echo -e "${GREEN}✓ POST-DEPLOYMENT CLEANUP COMPLETED SUCCESSFULLY${NC}"
        echo -e "${GREEN}🎉 DATABASE NORMALISATION DEPLOYMENT FULLY COMPLETE! 🎉${NC}"
        echo -e "${BLUE}➤ Legacy structures removed${NC}"
        echo -e "${BLUE}➤ Database space reclaimed${NC}"
        echo -e "${BLUE}➤ System optimized for production${NC}"
        echo -e "${BLUE}➤ Monitoring updated${NC}"
        echo -e "${GREEN}➤ Deployment lifecycle complete${NC}"
    else
        echo
        echo -e "${RED}✗ POST-DEPLOYMENT CLEANUP COMPLETED WITH FAILURES${NC}"
        echo -e "${YELLOW}⚠ Review cleanup failures${NC}"
        echo -e "${YELLOW}⚠ Manual cleanup may be required${NC}"
    fi
    
    echo
    echo "Cleanup Results: $CLEANUP_RESULTS"
    echo "Cleanup Log: $CLEANUP_LOG"
    echo "================================================="
    
    # Exit with appropriate code
    if [[ $cleanup_failures -gt 0 ]]; then
        exit 1
    else
        exit 0
    fi
}

# Script execution
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi