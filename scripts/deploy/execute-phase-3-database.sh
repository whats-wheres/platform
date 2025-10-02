#!/bin/bash

# Phase 3: Database Migration Execution Script
# References: scripts/deploy/database-migration.sql
#           docs/database-normalization/sql/normalized-schema.sql
# Purpose: Execute normalized schema creation with progress monitoring

set -euo pipefail

# Source common deployment functions
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

# Configuration
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
DEPLOY_LOG_DIR="${DEPLOY_LOG_DIR:-$PROJECT_ROOT/logs/deployment}"
PHASE_LOG="$DEPLOY_LOG_DIR/phase-3-database-$(date +%Y%m%d-%H%M%S).log"
MIGRATION_RESULTS="$DEPLOY_LOG_DIR/phase-3-results.json"
MAINTENANCE_MODE_FILE="$PROJECT_ROOT/maintenance.flag"

# Run preflight checks (from common.sh)
preflight_checks || exit 1

# Logging setup
mkdir -p "$(dirname "$PHASE_LOG")"
exec > >(tee -a "$PHASE_LOG")
exec 2>&1

echo "================================================="
echo "PHASE 3: DATABASE MIGRATION"
echo "================================================="
echo "Start Time: $(date '+%Y-%m-%d %H:%M:%S')"
echo "Script: $0"
echo "Project Root: $PROJECT_ROOT"
echo "Log File: $PHASE_LOG"
echo "================================================="
echo

# Migration tracking
migration_operations=0
migration_successes=0
migration_failures=0

log_migration_result() {
    local operation=$1
    local status=$2
    local message=$3
    local details=${4:-""}
    local duration=${5:-0}
    
    # Use common.sh helper to build JSON object safely
    local result_entry=$(build_json_object "$operation" "$status" "$message" "$details" "$duration")
    
    # Initialize results file if it doesn't exist
    if [[ ! -f "$MIGRATION_RESULTS" ]]; then
        create_phase_result "3" "operations" "$MIGRATION_RESULTS"
    fi
    
    # Add result to JSON file using common helper
    append_json_array "$MIGRATION_RESULTS" "operations" "$result_entry"
    
    # Log to console with common logging function
    if [[ "$status" == "SUCCESS" ]]; then
        log_common "SUCCESS" "$operation - $message"
        ((migration_successes++))
    elif [[ "$status" == "FAIL" ]]; then
        log_common "ERROR" "$operation - $message"
        if [[ -n "$details" ]]; then
            log_common "ERROR" "Details: $details"
        fi
        ((migration_failures++))
    else
        echo -e "${YELLOW}⚠ WARNING${NC}: $operation - $message"
    fi
    
    ((migration_operations++))
}

# Enable maintenance mode via centralised Django command
enable_maintenance_mode() {
    echo -e "${BLUE}Enabling Maintenance Mode...${NC}"
    
    local maintenance_start=$(date +%s)
    
    # Use centralised Django management command
    cd "$PROJECT_ROOT"
    if $COMPOSE_CMD exec -T api python manage.py maintenance_mode enable \
        --reason "Database normalisation deployment in progress" \
        --duration 120 \
        --notify-users \
        ${MAINTENANCE_ENDPOINT:+--update-lb}; then
        
        log_migration_result "Maintenance Mode" "SUCCESS" "Maintenance mode enabled via Django command" "$MAINTENANCE_MODE_FILE"
    else
        # Fallback to direct file creation if Django command fails
        echo -e "${YELLOW}Django command failed, using fallback method${NC}"
        
        cat > "$MAINTENANCE_MODE_FILE" << EOF
{
    "maintenance_mode": true,
    "start_time": "$(date -Iseconds)",
    "reason": "Database normalisation deployment in progress",
    "estimated_duration": "60-120 minutes",
    "enabled_by": "fallback_script"
}
EOF
        log_migration_result "Maintenance Mode" "WARNING" "Maintenance mode enabled via fallback" "$MAINTENANCE_MODE_FILE"
    fi
    
    local maintenance_end=$(date +%s)
    local duration=$((maintenance_end - maintenance_start))
    
    return 0
}

# Establish dedicated database connection
establish_database_connection() {
    echo -e "${BLUE}Establishing Database Connection...${NC}"
    
    cd "$PROJECT_ROOT"
    
    # Auto-detect database service name
    local db_service
    db_service=$(detect_db_service 2>/dev/null || echo "db")
    
    # Verify database is accessible
    if ! $COMPOSE_CMD exec -T "$db_service" pg_isready -q; then
        log_migration_result "Database Connection" "FAIL" "Database is not accessible (service: $db_service)"
        return 1
    fi
    
    # Test database connection with a simple query
    if db_exec -c "SELECT 1;" > /dev/null 2>&1; then
        log_migration_result "Database Connection" "SUCCESS" "Database connection established (service: $db_service)"
    else
        log_migration_result "Database Connection" "FAIL" "Database connection test failed"
        return 1
    fi
    
    # Check current database state
    local table_count
    table_count=$(db_exec -t -c \
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public';" 2>/dev/null | xargs || echo 0)
    
    log_migration_result "Database State" "SUCCESS" "Current database has $table_count tables"
    
    return 0
}

# Validate current schema state
validate_schema_state() {
    echo -e "${BLUE}Validating Current Schema State...${NC}"
    
    cd "$PROJECT_ROOT"
    
    # Check for legacy dataset table
    local legacy_exists
    legacy_exists=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c \
        "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'datasets_dataset');" \
        2>/dev/null | xargs || echo "f")
    
    if [[ "$legacy_exists" == "t" ]]; then
        # Get record count from legacy table
        local legacy_count
        legacy_count=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c \
            "SELECT COUNT(*) FROM datasets_dataset;" 2>/dev/null | xargs || echo 0)
        
        log_migration_result "Legacy Table" "SUCCESS" "Legacy table exists with $legacy_count records"
        
        # Store baseline count for validation
        local temp_file=$(mktemp)
        exec_jq --arg count "$legacy_count" '.baseline_record_count = ($count | tonumber)' "$MIGRATION_RESULTS" > "$temp_file"
        mv "$temp_file" "$MIGRATION_RESULTS"
    else
        log_migration_result "Legacy Table" "FAIL" "Legacy dataset table not found - cannot proceed with normalization"
        return 1
    fi
    
    # Check for existing normalized tables (updated names)
    local normalized_tables=(
        'datasets_datasetmetadata'
        'datasets_datasetcoverage'
        'datasets_datasetusage'
        'datasets_datasetendpoint'
        'datasets_country'
        'datasets_datasetcountry'
        'datasets_classification'
        'datasets_datasetclassification'
    )
    
    local existing_normalized=()
    for table in "${normalized_tables[@]}"; do
        local exists
        exists=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c \
            "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_schema = 'public' AND table_name = '$table');" \
            2>/dev/null | xargs || echo "f")
        
        if [[ "$exists" == "t" ]]; then
            existing_normalized+=("$table")
        fi
    done
    
    if [[ ${#existing_normalized[@]} -gt 0 ]]; then
        log_migration_result "Normalized Tables" "WARNING" "Some normalized tables already exist" "${existing_normalized[*]}"
        # This might be a retry - we'll handle it in the migration logic
    else
        log_migration_result "Normalized Tables" "SUCCESS" "No normalized tables found - ready for fresh migration"
    fi
    
    return 0
}

# Execute Django migrations and normalized schema migration
create_normalized_schema() {
    echo -e "${BLUE}Creating Normalized Schema via Django Migrations...${NC}"
    
    local schema_start=$(date +%s)
    
    cd "$PROJECT_ROOT"
    
    # Use standardized compose command from common.sh
    local compose_cmd="$COMPOSE_CMD"
    
    # Run Django migrations to create normalized schema
    local migration_output_file="/tmp/django-migrations-$(date +%s).log"
    
    # First, ensure migrations are up to date
    if ! $compose_cmd exec -T api python manage.py makemigrations --check > "$migration_output_file" 2>&1; then
        log_migration_result "Migration Check" "WARNING" "Unapplied migrations detected, creating them"
        
        if ! $compose_cmd exec -T api python manage.py makemigrations >> "$migration_output_file" 2>&1; then
            log_migration_result "Schema Creation" "FAIL" "Failed to create Django migrations" "Check $migration_output_file"
            return 1
        fi
    fi
    
    # Apply all standard Django migrations first
    if ! $compose_cmd exec -T api python manage.py migrate >> "$migration_output_file" 2>&1; then
        log_migration_result "Schema Creation" "FAIL" "Django migrations failed" "Check $migration_output_file for details"
        return 1
    fi
    
    # Now run the normalized schema migration using our management command
    local normalized_migration_file="/tmp/normalized-migration-$(date +%s).log"
    
    if $compose_cmd exec -T api python manage.py migrate_normalized_schema --batch-size=500 --export-report="/tmp/migration-report.json" >> "$normalized_migration_file" 2>&1; then
        local schema_end=$(date +%s)
        local duration=$((schema_end - schema_start))
        
        log_migration_result "Schema Creation" "SUCCESS" "Django migrations and normalized schema migration completed in ${duration}s" "Django + normalized migration" "$duration"
    else
        log_migration_result "Schema Creation" "FAIL" "Normalized schema migration failed" "Check $normalized_migration_file for details"
        return 1
    fi
    
    # Verify all normalized tables were created (correct table names)
    local created_tables=()
    local normalized_tables=(
        'datasets_dataset'
        'datasets_datasetmetadata'
        'datasets_datasetcoverage'
        'datasets_datasetusage'
        'datasets_datasetendpoint'
        'datasets_country'
        'datasets_datasetcountry'
        'datasets_classification'
        'datasets_datasetclassification'
    )
    
    for table in "${normalized_tables[@]}"; do
        local exists
        exists=$($compose_cmd exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c \
            "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_schema = 'public' AND table_name = '$table');" \
            2>/dev/null | xargs || echo "f")
        
        if [[ "$exists" == "t" ]]; then
            created_tables+=("$table")
        fi
    done
    
    if [[ ${#created_tables[@]} -eq ${#normalized_tables[@]} ]]; then
        log_migration_result "Table Verification" "SUCCESS" "All ${#created_tables[@]} normalized tables created" "${created_tables[*]}"
    else
        log_migration_result "Table Verification" "FAIL" "Not all normalized tables created" "Created: ${created_tables[*]}"
        return 1
    fi
    
    return 0
}

# Data migration is now handled by the Django management command in create_normalized_schema()
# This function is kept for backward compatibility and validation
migrate_data() {
    echo -e "${BLUE}Validating Data Migration Results...${NC}"
    
    local validation_start=$(date +%s)
    
    cd "$PROJECT_ROOT"
    
    # The actual data migration was handled by the Django management command
    # Here we just validate that the migration was successful
    
    # Get counts from the normalized tables to verify migration
    local dataset_count
    dataset_count=$($COMPOSE_CMD exec -T api python manage.py shell -c \
        "from datasets.models import Dataset; print(Dataset.objects.count())" 2>/dev/null | tail -1 || echo 0)
    
    local coverage_count
    coverage_count=$($COMPOSE_CMD exec -T api python manage.py shell -c \
        "from datasets.models import DatasetCoverage; print(DatasetCoverage.objects.count())" 2>/dev/null | tail -1 || echo 0)
    
    local usage_count
    usage_count=$($COMPOSE_CMD exec -T api python manage.py shell -c \
        "from datasets.models import DatasetUsage; print(DatasetUsage.objects.count())" 2>/dev/null | tail -1 || echo 0)
    
    # Validate that we have reasonable data
    if [[ $dataset_count -gt 0 ]]; then
        local validation_end=$(date +%s)
        local duration=$((validation_end - validation_start))
        
        log_migration_result "Data Migration" "SUCCESS" "Migration validation completed: $dataset_count datasets, $coverage_count coverage, $usage_count usage records" "Django management command" "$duration"
        
        # Store the final count for other validation functions
        local temp_file=$(mktemp)
        exec_jq --arg count "$dataset_count" '.final_record_count = ($count | tonumber)' "$MIGRATION_RESULTS" > "$temp_file"
        mv "$temp_file" "$MIGRATION_RESULTS"
    else
        log_migration_result "Data Migration" "FAIL" "No datasets found after migration" "Dataset count: $dataset_count"
        return 1
    fi
    
    return 0
}

# Create performance indexes
create_indexes() {
    echo -e "${BLUE}Creating Performance Indexes...${NC}"
    
    local index_start=$(date +%s)
    
    cd "$PROJECT_ROOT"
    
    # Execute index creation SQL
    local indexes_sql="$PROJECT_ROOT/docs/database-normalization/sql/indexes.sql"
    
    if [[ ! -f "$indexes_sql" ]]; then
        log_migration_result "Index Creation" "FAIL" "Indexes SQL file not found" "$indexes_sql"
        return 1
    fi
    
    # Create indexes using CONCURRENTLY where possible
    local index_output_file="/tmp/index-creation-$(date +%s).log"
    
    if db_exec psql -U "$DB_USER" -d "$DB_NAME" \
        -f - < "$indexes_sql" > "$index_output_file" 2>&1; then
        
        local index_end=$(date +%s)
        local duration=$((index_end - index_start))
        
        # Verify indexes were created
        local index_count
        index_count=$(db_exec psql -U "$DB_USER" -d "$DB_NAME" -t -c \
            "SELECT COUNT(*) FROM pg_indexes WHERE tablename LIKE 'datasets_%' AND schemaname = 'public';" \
            2>/dev/null | xargs || echo 0)
        
        log_migration_result "Index Creation" "SUCCESS" "Created $index_count indexes in ${duration}s" "$indexes_sql" "$duration"
    else
        log_migration_result "Index Creation" "FAIL" "Index creation failed" "Check $index_output_file for details"
        return 1
    fi
    
    return 0
}

# Add foreign key constraints
validate_schema_constraints() {
    echo -e "${BLUE}Validating Schema Constraints...${NC}"
    
    local validation_start=$(date +%s)
    
    cd "$PROJECT_ROOT"
    
    # Check that Django migrations created proper foreign key constraints
    local constraint_checks=(
        "SELECT conname FROM pg_constraint WHERE conname LIKE 'datasets_datasetmetadata%dataset_id%';"
        "SELECT conname FROM pg_constraint WHERE conname LIKE 'datasets_datasetcoverage%dataset_id%';"
        "SELECT conname FROM pg_constraint WHERE conname LIKE 'datasets_datasetusage%dataset_id%';"
        "SELECT conname FROM pg_constraint WHERE conname LIKE 'datasets_datasetendpoint%dataset_id%';"
    )
    
    local constraint_count=0
    local missing_constraints=0
    
    for check_sql in "${constraint_checks[@]}"; do
        local result
        result=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c "$check_sql" 2>/dev/null | xargs || echo "")
        
        if [[ -n "$result" ]]; then
            ((constraint_count++))
        else
            ((missing_constraints++))
        fi
    done
    
    local validation_end=$(date +%s)
    local duration=$((validation_end - validation_start))
    
    if [[ $missing_constraints -eq 0 ]]; then
        log_migration_result "Schema Constraints" "SUCCESS" "Found $constraint_count valid FK constraints" "" "$duration"
    else
        log_migration_result "Schema Constraints" "WARNING" "$missing_constraints FK constraints missing (Django may not have created them yet)" "" "$duration"
    fi
    
    return 0
}

# Validate data integrity after migration
validate_data_integrity() {
    echo -e "${BLUE}Validating Data Integrity...${NC}"
    
    cd "$PROJECT_ROOT"
    
    # Check for missing core data
    local missing_titles
    missing_titles=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c \
        "SELECT COUNT(*) FROM datasets_dataset WHERE title IS NULL OR title = '';" \
        2>/dev/null | xargs || echo 0)
    
    if [[ $missing_titles -eq 0 ]]; then
        log_migration_result "Core Data Validation" "SUCCESS" "All datasets have titles"
    else
        log_migration_result "Core Data Validation" "WARNING" "Found $missing_titles datasets without titles"
    fi
    
    # Check referential integrity for normalised tables
    local metadata_orphans
    metadata_orphans=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c \
        "SELECT COUNT(*) FROM datasets_datasetmetadata dm 
         LEFT JOIN datasets_dataset d ON dm.dataset_id = d.id 
         WHERE d.id IS NULL;" \
        2>/dev/null | xargs || echo 0)
    
    local coverage_orphans  
    coverage_orphans=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c \
        "SELECT COUNT(*) FROM datasets_datasetcoverage dc 
         LEFT JOIN datasets_dataset d ON dc.dataset_id = d.id 
         WHERE d.id IS NULL;" \
        2>/dev/null | xargs || echo 0)
    
    local usage_orphans
    usage_orphans=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c \
        "SELECT COUNT(*) FROM datasets_datasetusage du 
         LEFT JOIN datasets_dataset d ON du.dataset_id = d.id 
         WHERE d.id IS NULL;" \
        2>/dev/null | xargs || echo 0)
    
    local total_orphans=$((metadata_orphans + coverage_orphans + usage_orphans))
    
    if [[ $total_orphans -eq 0 ]]; then
        log_migration_result "Referential Integrity" "SUCCESS" "All FK relationships are valid"
    else
        log_migration_result "Referential Integrity" "WARNING" "Found orphaned records" "Metadata: $metadata_orphans, Coverage: $coverage_orphans, Usage: $usage_orphans"
    fi
    
    # Verify data consistency
    local legacy_count
    legacy_count=$(exec_jq -r '.baseline_record_count // 0' "$MIGRATION_RESULTS")
    
    local normalized_count
    normalized_count=$(db_exec psql -U "$DB_USER" -d "$DB_NAME" -t -c \
        "SELECT COUNT(*) FROM datasets_dataset;" 2>/dev/null | xargs || echo 0)
    
    if [[ $normalized_count -eq $legacy_count ]] && [[ $normalized_count -gt 0 ]]; then
        log_migration_result "Data Consistency" "SUCCESS" "Data migration is consistent: $normalized_count records"
    else
        log_migration_result "Data Consistency" "FAIL" "Data inconsistency detected" "Legacy: $legacy_count, Normalized: $normalized_count"
        return 1
    fi
    
    return 0
}

# Test query performance with new schema
test_performance() {
    echo -e "${BLUE}Testing Query Performance...${NC}"
    
    cd "$PROJECT_ROOT"
    
    # Test basic normalized query performance
    local perf_start=$(date +%s%3N)  # milliseconds
    
    $COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c \
        "SELECT COUNT(*) FROM datasets_dataset d 
         LEFT JOIN datasets_datasetmetadata dm ON d.id = dm.dataset_id 
         LEFT JOIN datasets_datasetcoverage dc ON d.id = dc.dataset_id 
         LEFT JOIN datasets_datasetusage du ON d.id = du.dataset_id;" \
        > /dev/null 2>&1
    
    local perf_end=$(date +%s%3N)
    local query_time=$((perf_end - perf_start))
    
    if [[ $query_time -lt 5000 ]]; then  # Less than 5 seconds
        log_migration_result "Query Performance" "SUCCESS" "Join query completed in ${query_time}ms"
    elif [[ $query_time -lt 10000 ]]; then  # Less than 10 seconds
        log_migration_result "Query Performance" "WARNING" "Join query took ${query_time}ms (acceptable but slow)"
    else
        log_migration_result "Query Performance" "FAIL" "Join query took ${query_time}ms (too slow)"
        return 1
    fi
    
    # Test spatial query if available
    local spatial_query_time=0
    local spatial_perf_start=$(date +%s%3N)
    
    if db_exec psql -U "$DB_USER" -d "$DB_NAME" -c \
        "SELECT COUNT(*) FROM datasets_datasetcoverage WHERE bbox IS NOT NULL;" \
        > /dev/null 2>&1; then
        
        local spatial_perf_end=$(date +%s%3N)
        spatial_query_time=$((spatial_perf_end - spatial_perf_start))
        
        log_migration_result "Spatial Query Performance" "SUCCESS" "Spatial query completed in ${spatial_query_time}ms"
    else
        log_migration_result "Spatial Query Performance" "WARNING" "Spatial query test failed"
    fi
    
    return 0
}

# Prepare rollback points
prepare_rollback() {
    echo -e "${BLUE}Preparing Rollback Points...${NC}"
    
    # Create rollback checkpoint information
    local rollback_file="/tmp/migration-rollback-$(date +%s).json"
    
    local rollback_info="{
        \"checkpoint_time\": \"$(date -Iseconds)\",
        \"migration_phase\": \"completed\",
        \"rollback_method\": \"backup_restoration\",
        \"backup_location\": \"$(ls -1t /tmp/deployment-backups/backup-*/database-backup.sql.gz 2>/dev/null | head -1 || echo 'none')\",
        \"legacy_table_preserved\": true,
        \"normalized_tables_created\": true,
        \"data_migrated\": true
    }"
    
    echo "$rollback_info" | exec_jq . > "$rollback_file"
    
    log_migration_result "Rollback Preparation" "SUCCESS" "Rollback checkpoint created" "$rollback_file"
    
    return 0
}

# Generate migration summary
generate_migration_summary() {
    echo -e "${BLUE}Generating Migration Summary...${NC}"
    
    local duration=$(($(date +%s) - phase_start_time))
    
    # Use common helper to update phase summary with duration_seconds
    update_phase_summary "$MIGRATION_RESULTS" "$migration_operations" "$migration_successes" "$migration_failures" "$duration"
    
    local success_rate=0
    if [[ $migration_operations -gt 0 ]]; then
        success_rate=$(( (migration_successes * 100) / migration_operations ))
    fi
    
    log_migration_result "Migration Summary" "SUCCESS" "Phase 3 migration completed" "Success rate: ${success_rate}%"
    
    return 0
}

# Main execution
main() {
    local phase_start_time=$(date +%s)
    echo "Starting Phase 3: Database Migration"
    echo
    
    # Initialize results file
    create_phase_result "3" "operations" "$MIGRATION_RESULTS"
    
    # Execute migration operations in sequence
    enable_maintenance_mode || {
        echo -e "${RED}✗ PHASE 3 FAILED: Could not enable maintenance mode${NC}"
        exit 1
    }
    
    establish_database_connection || {
        echo -e "${RED}✗ PHASE 3 FAILED: Database connection failed${NC}"
        exit 1
    }
    
    validate_schema_state || {
        echo -e "${RED}✗ PHASE 3 FAILED: Schema validation failed${NC}"
        exit 1
    }
    
    create_normalized_schema || {
        echo -e "${RED}✗ PHASE 3 FAILED: Schema creation failed${NC}"
        exit 1
    }
    
    migrate_data || {
        echo -e "${RED}✗ PHASE 3 FAILED: Data migration failed${NC}"
        exit 1
    }
    
    create_indexes || {
        echo -e "${RED}✗ PHASE 3 FAILED: Index creation failed${NC}"
        exit 1
    }
    
    validate_schema_constraints || true  # Non-critical
    
    validate_data_integrity || {
        echo -e "${RED}✗ PHASE 3 FAILED: Data integrity validation failed${NC}"
        exit 1
    }
    
    test_performance || true  # Non-critical
    prepare_rollback || true
    generate_migration_summary || true
    
    # Calculate execution time
    local phase_end_time=$(date +%s)
    local duration=$((phase_end_time - phase_start_time))
    local hours=$((duration / 3600))
    local minutes=$(( (duration % 3600) / 60 ))
    local seconds=$((duration % 60))
    
    echo
    echo "================================================="
    echo "PHASE 3 DATABASE MIGRATION SUMMARY"
    echo "================================================="
    echo "End Time: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "Duration: ${hours}h ${minutes}m ${seconds}s"
    echo "Total Operations: $migration_operations"
    echo -e "${GREEN}Successes: $migration_successes${NC}"
    echo -e "${RED}Failures: $migration_failures${NC}"
    
    if [[ $migration_failures -eq 0 ]]; then
        echo
        echo -e "${GREEN}✓ PHASE 3 COMPLETED SUCCESSFULLY${NC}"
        echo -e "${BLUE}➤ Database normalized successfully${NC}"
        echo -e "${BLUE}➤ Legacy and normalized tables coexist${NC}"
        echo -e "${BLUE}➤ Ready to proceed to Phase 4: Application Deployment${NC}"
        echo -e "${YELLOW}➤ System remains in maintenance mode${NC}"
    else
        echo
        echo -e "${RED}✗ PHASE 3 COMPLETED WITH FAILURES${NC}"
        echo -e "${YELLOW}⚠ Review migration failures before proceeding${NC}"
        echo -e "${YELLOW}⚠ System remains in maintenance mode${NC}"
    fi
    
    echo
    echo "Migration Results: $MIGRATION_RESULTS"
    echo "Phase Log: $PHASE_LOG"
    echo "Maintenance Mode: $MAINTENANCE_MODE_FILE"
    echo "================================================="
    
    # Exit with appropriate code
    if [[ $migration_failures -gt 0 ]]; then
        exit 1
    else
        exit 0
    fi
}

# Script execution
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi