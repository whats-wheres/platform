#!/bin/bash

# Phase 2: Backup Creation Execution Script
# References: scripts/deploy/production-deployment.sh
# Purpose: Create comprehensive verified backups before deployment

set -euo pipefail

# Source common deployment functions
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

# Configuration
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
DEPLOY_LOG_DIR="${DEPLOY_LOG_DIR:-$PROJECT_ROOT/logs/deployment}"
PHASE_LOG="$DEPLOY_LOG_DIR/phase-2-backup-$(date +%Y%m%d-%H%M%S).log"
BACKUP_RESULTS="$DEPLOY_LOG_DIR/phase-2-results.json"
BACKUP_ROOT="/tmp/deployment-backups"
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
BACKUP_DIR="$BACKUP_ROOT/backup-$TIMESTAMP"

# Run preflight checks
if ! preflight_checks; then
    echo "Preflight checks failed" >&2
    exit 1
fi

# Logging setup
mkdir -p "$(dirname "$PHASE_LOG")"
exec > >(tee -a "$PHASE_LOG")
exec 2>&1

echo "================================================="
echo "PHASE 2: BACKUP CREATION"
echo "================================================="
echo "Start Time: $(date '+%Y-%m-%d %H:%M:%S')"
echo "Script: $0"
echo "Project Root: $PROJECT_ROOT"
echo "Database: $DB_NAME"
echo "Backup Directory: $BACKUP_DIR"
echo "Log File: $PHASE_LOG"
echo "================================================="
echo

# Backup tracking
backup_operations=0
backup_successes=0
backup_failures=0

log_backup_result() {
    local operation=$1
    local status=$2
    local message=$3
    local details=${4:-""}
    local size=${5:-0}
    
    # Use common.sh helper to build JSON object safely
    local result_entry=$(build_json_object "$operation" "$status" "$message" "$details" "$size")
    
    # Initialize results file if it doesn't exist
    if [[ ! -f "$BACKUP_RESULTS" ]]; then
        create_phase_result "2" "operations" "$BACKUP_RESULTS"
    fi
    
    # Add result to JSON file using common helper
    append_json_array "$BACKUP_RESULTS" "operations" "$result_entry"
    
    # Log to console with common logging function
    if [[ "$status" == "SUCCESS" ]]; then
        log_common "SUCCESS" "$operation - $message"
        ((backup_successes++))
    elif [[ "$status" == "FAIL" ]]; then
        log_common "ERROR" "$operation - $message"
        if [[ -n "$details" ]]; then
            log_common "ERROR" "Details: $details"
        fi
        ((backup_failures++))
    else
        log_common "WARN" "$operation - $message"
    fi
    
    ((backup_operations++))
}

# Pre-backup validation
validate_backup_prerequisites() {
    echo -e "${BLUE}Validating Backup Prerequisites...${NC}"
    
    # Create backup directory
    if mkdir -p "$BACKUP_DIR"; then
        log_backup_result "Directory Creation" "SUCCESS" "Backup directory created" "$BACKUP_DIR"
    else
        log_backup_result "Directory Creation" "FAIL" "Failed to create backup directory" "$BACKUP_DIR"
        return 1
    fi
    
    # Check available disk space
    local available_space
    if available_space=$(df "$BACKUP_ROOT" | tail -1 | awk '{print $4}'); then
        local available_gb=$((available_space / 1024 / 1024))
        if [[ $available_gb -lt 20 ]]; then
            log_backup_result "Disk Space Check" "FAIL" "Insufficient backup storage space" "${available_gb}GB available, need 20GB minimum"
            return 1
        else
            log_backup_result "Disk Space Check" "SUCCESS" "Adequate storage space available" "${available_gb}GB available"
        fi
    else
        log_backup_result "Disk Space Check" "FAIL" "Could not check available disk space"
        return 1
    fi
    
    # Verify database connectivity
    if db_exec pg_isready -q; then
        log_backup_result "Database Connection" "SUCCESS" "Database is accessible for backup"
    else
        log_backup_result "Database Connection" "FAIL" "Database is not accessible"
        return 1
    fi
    
    # Check Docker services are running
    cd "$PROJECT_ROOT"
    local running_services
    running_services=$(compose_exec ps --services --filter "status=running" | wc -l)
    
    if [[ $running_services -lt 2 ]]; then
        log_backup_result "Service Status" "FAIL" "Insufficient services running" "Only $running_services services running"
        return 1
    else
        log_backup_result "Service Status" "SUCCESS" "Services are running for backup" "$running_services services running"
    fi
    
    return 0
}

# Database backup
backup_database() {
    echo -e "${BLUE}Creating Database Backup...${NC}"
    
    local db_backup_file="$BACKUP_DIR/database-backup.sql"
    local db_backup_compressed="$BACKUP_DIR/database-backup.sql.gz"
    
    cd "$PROJECT_ROOT"
    
    # Create database dump
    local backup_start=$(date +%s)
    
    if db_exec pg_dump -U "$DB_USER" -d "$DB_NAME" --verbose > "$db_backup_file" 2>"$BACKUP_DIR/db-backup.log"; then
        local backup_end=$(date +%s)
        local duration=$((backup_end - backup_start))
        local file_size=$(stat -f%z "$db_backup_file" 2>/dev/null || stat -c%s "$db_backup_file" 2>/dev/null || echo 0)
        
        log_backup_result "Database Dump" "SUCCESS" "Database dump completed in ${duration}s" "$db_backup_file" "$file_size"
        
        # Compress the backup
        if gzip "$db_backup_file"; then
            local compressed_size=$(stat -f%z "$db_backup_compressed" 2>/dev/null || stat -c%s "$db_backup_compressed" 2>/dev/null || echo 0)
            log_backup_result "Database Compression" "SUCCESS" "Database backup compressed" "$db_backup_compressed" "$compressed_size"
        else
            log_backup_result "Database Compression" "WARNING" "Failed to compress database backup"
        fi
    else
        log_backup_result "Database Dump" "FAIL" "Database dump failed" "Check $BACKUP_DIR/db-backup.log for details"
        return 1
    fi
    
    # Create schema-only backup for faster restoration testing
    local schema_backup_file="$BACKUP_DIR/database-schema.sql"
    
    if db_exec pg_dump -U "$DB_USER" -d "$DB_NAME" --schema-only > "$schema_backup_file" 2>/dev/null; then
        local schema_size=$(stat -f%z "$schema_backup_file" 2>/dev/null || stat -c%s "$schema_backup_file" 2>/dev/null || echo 0)
        log_backup_result "Schema Backup" "SUCCESS" "Schema-only backup created" "$schema_backup_file" "$schema_size"
    else
        log_backup_result "Schema Backup" "WARNING" "Schema backup failed"
    fi
    
    return 0
}

# Configuration files backup
backup_configuration() {
    echo -e "${BLUE}Creating Configuration Backup...${NC}"
    
    local config_backup_dir="$BACKUP_DIR/configuration"
    mkdir -p "$config_backup_dir"
    
    # List of configuration files to backup
    local config_files=(
        "docker-compose.yml"
        ".env"
        ".env.production" 
        "nginx.conf"
        "requirements.txt"
        "package.json"
    )
    
    local config_dirs=(
        "gis_data_platform/api/gis_data_platform"
        "gis_data_platform/frontend/src/config"
        "config"
    )
    
    local backed_up_files=0
    local failed_files=0
    
    # Backup individual configuration files
    for config_file in "${config_files[@]}"; do
        local source_path="$PROJECT_ROOT/$config_file"
        local dest_path="$config_backup_dir/$config_file"
        
        if [[ -f "$source_path" ]]; then
            if cp "$source_path" "$dest_path"; then
                local file_size=$(stat -f%z "$dest_path" 2>/dev/null || stat -c%s "$dest_path" 2>/dev/null || echo 0)
                log_backup_result "Config File: $config_file" "SUCCESS" "Configuration file backed up" "$dest_path" "$file_size"
                ((backed_up_files++))
            else
                log_backup_result "Config File: $config_file" "FAIL" "Failed to backup configuration file" "$source_path"
                ((failed_files++))
            fi
        else
            log_backup_result "Config File: $config_file" "WARNING" "Configuration file not found" "$source_path"
        fi
    done
    
    # Backup configuration directories
    for config_dir in "${config_dirs[@]}"; do
        local source_dir="$PROJECT_ROOT/$config_dir"
        local dest_dir="$config_backup_dir/$(basename "$config_dir")"
        
        if [[ -d "$source_dir" ]]; then
            if cp -r "$source_dir" "$dest_dir"; then
                local dir_size=$(du -sb "$dest_dir" 2>/dev/null | cut -f1 || echo 0)
                log_backup_result "Config Dir: $config_dir" "SUCCESS" "Configuration directory backed up" "$dest_dir" "$dir_size"
                ((backed_up_files++))
            else
                log_backup_result "Config Dir: $config_dir" "FAIL" "Failed to backup configuration directory" "$source_dir"
                ((failed_files++))
            fi
        else
            log_backup_result "Config Dir: $config_dir" "WARNING" "Configuration directory not found" "$source_dir"
        fi
    done
    
    # Create configuration manifest
    local manifest_file="$config_backup_dir/backup-manifest.json"
    local manifest_content="{
        \"backup_timestamp\": \"$(date -Iseconds)\",
        \"total_files\": $((backed_up_files + failed_files)),
        \"successful_backups\": $backed_up_files,
        \"failed_backups\": $failed_files,
        \"source_project_root\": \"$PROJECT_ROOT\"
    }"
    
    echo "$manifest_content" | jq . > "$manifest_file"
    log_backup_result "Configuration Manifest" "SUCCESS" "Configuration backup manifest created" "$manifest_file"
    
    return 0
}

# Application code backup
backup_application_code() {
    echo -e "${BLUE}Creating Application Code Backup...${NC}"
    
    local code_backup_file="$BACKUP_DIR/application-code.tar.gz"
    
    cd "$PROJECT_ROOT"
    
    # Create code archive excluding unnecessary files
    local exclude_patterns=(
        "--exclude=*.pyc"
        "--exclude=__pycache__"
        "--exclude=node_modules"
        "--exclude=.git"
        "--exclude=*.log" 
        "--exclude=tmp"
        "--exclude=logs"
        "--exclude=.DS_Store"
        "--exclude=*.swp"
        "--exclude=*.swo"
        "--exclude=venv"
        "--exclude=.env*"
    )
    
    local backup_start=$(date +%s)
    
    if tar -czf "$code_backup_file" "${exclude_patterns[@]}" \
        gis_data_platform/ \
        scripts/ \
        docs/ \
        requirements.txt \
        package.json \
        README.md \
        2>"$BACKUP_DIR/code-backup.log"; then
        
        local backup_end=$(date +%s)
        local duration=$((backup_end - backup_start))
        local file_size=$(stat -f%z "$code_backup_file" 2>/dev/null || stat -c%s "$code_backup_file" 2>/dev/null || echo 0)
        
        log_backup_result "Application Code" "SUCCESS" "Code backup completed in ${duration}s" "$code_backup_file" "$file_size"
    else
        log_backup_result "Application Code" "FAIL" "Code backup failed" "Check $BACKUP_DIR/code-backup.log for details"
        return 1
    fi
    
    # Create git state backup if .git exists
    if [[ -d "$PROJECT_ROOT/.git" ]]; then
        local git_info_file="$BACKUP_DIR/git-state.json"
        local git_info="{
            \"branch\": \"$(git branch --show-current 2>/dev/null || echo 'unknown')\",
            \"commit_hash\": \"$(git rev-parse HEAD 2>/dev/null || echo 'unknown')\",
            \"commit_message\": \"$(git log -1 --pretty=%B 2>/dev/null | head -1 || echo 'unknown')\",
            \"status\": \"$(git status --porcelain 2>/dev/null || echo 'unknown')\",
            \"remote_url\": \"$(git remote get-url origin 2>/dev/null || echo 'unknown')\"
        }"
        
        echo "$git_info" | jq . > "$git_info_file"
        log_backup_result "Git State" "SUCCESS" "Git repository state captured" "$git_info_file"
    fi
    
    return 0
}

# Docker state backup
backup_docker_state() {
    echo -e "${BLUE}Creating Docker State Backup...${NC}"
    
    local docker_backup_dir="$BACKUP_DIR/docker-state"
    mkdir -p "$docker_backup_dir"
    
    cd "$PROJECT_ROOT"
    
    # Backup Docker Compose configuration
    if [[ -f "docker-compose.yml" ]]; then
        if cp "docker-compose.yml" "$docker_backup_dir/"; then
            log_backup_result "Docker Compose Config" "SUCCESS" "Docker Compose configuration backed up"
        else
            log_backup_result "Docker Compose Config" "FAIL" "Failed to backup Docker Compose configuration"
        fi
    fi
    
    # Backup additional compose files
    local compose_files=(docker-compose.override.yml docker-compose.prod.yml)
    for compose_file in "${compose_files[@]}"; do
        if [[ -f "$compose_file" ]]; then
            if cp "$compose_file" "$docker_backup_dir/"; then
                log_backup_result "Docker Compose: $compose_file" "SUCCESS" "Additional compose file backed up"
            else
                log_backup_result "Docker Compose: $compose_file" "FAIL" "Failed to backup compose file"
            fi
        fi
    done
    
    # Capture current container state
    local container_state_file="$docker_backup_dir/container-state.json"
    if compose_exec ps --format json > "$container_state_file" 2>/dev/null; then
        log_backup_result "Container State" "SUCCESS" "Container state captured" "$container_state_file"
    else
        log_backup_result "Container State" "WARNING" "Could not capture container state"
    fi
    
    # Capture Docker images information
    local images_file="$docker_backup_dir/images.txt"
    if docker images --format "table {{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.Created}}\t{{.Size}}" > "$images_file"; then
        log_backup_result "Docker Images" "SUCCESS" "Docker images list captured" "$images_file"
    else
        log_backup_result "Docker Images" "WARNING" "Could not capture Docker images list"
    fi
    
    # Backup specific volumes if they exist
    local volumes_backup_dir="$docker_backup_dir/volumes"
    mkdir -p "$volumes_backup_dir"
    
    # Get list of volumes used by the project
    local project_volumes
    if project_volumes=$(compose_exec config --volumes 2>/dev/null); then
        for volume in $project_volumes; do
            local volume_backup_file="$volumes_backup_dir/${volume}.tar.gz"
            
            # Create volume backup using a temporary container
            if docker run --rm -v "${volume}:/backup-source" -v "$volumes_backup_dir:/backup-dest" \
                busybox tar -czf "/backup-dest/${volume}.tar.gz" -C /backup-source . 2>/dev/null; then
                
                local volume_size=$(stat -f%z "$volume_backup_file" 2>/dev/null || stat -c%s "$volume_backup_file" 2>/dev/null || echo 0)
                log_backup_result "Docker Volume: $volume" "SUCCESS" "Volume backed up" "$volume_backup_file" "$volume_size"
            else
                log_backup_result "Docker Volume: $volume" "WARNING" "Could not backup volume"
            fi
        done
    else
        log_backup_result "Docker Volumes" "WARNING" "Could not list project volumes"
    fi
    
    return 0
}

# Backup verification
verify_backups() {
    echo -e "${BLUE}Verifying Backup Integrity...${NC}"
    
    local verification_failures=0
    
    # Verify database backup
    local db_backup_compressed="$BACKUP_DIR/database-backup.sql.gz"
    if [[ -f "$db_backup_compressed" ]]; then
        if gunzip -t "$db_backup_compressed" 2>/dev/null; then
            log_backup_result "DB Backup Verification" "SUCCESS" "Database backup file is valid"
        else
            log_backup_result "DB Backup Verification" "FAIL" "Database backup file is corrupted"
            ((verification_failures++))
        fi
    else
        log_backup_result "DB Backup Verification" "FAIL" "Database backup file not found"
        ((verification_failures++))
    fi
    
    # Verify code backup
    local code_backup_file="$BACKUP_DIR/application-code.tar.gz"
    if [[ -f "$code_backup_file" ]]; then
        if tar -tzf "$code_backup_file" >/dev/null 2>&1; then
            log_backup_result "Code Backup Verification" "SUCCESS" "Application code backup is valid"
        else
            log_backup_result "Code Backup Verification" "FAIL" "Application code backup is corrupted"
            ((verification_failures++))
        fi
    else
        log_backup_result "Code Backup Verification" "FAIL" "Application code backup not found"
        ((verification_failures++))
    fi
    
    # Verify configuration backup
    local config_backup_dir="$BACKUP_DIR/configuration"
    if [[ -d "$config_backup_dir" ]]; then
        local config_files_count
        config_files_count=$(find "$config_backup_dir" -type f | wc -l)
        if [[ $config_files_count -gt 0 ]]; then
            log_backup_result "Config Backup Verification" "SUCCESS" "Configuration backup contains $config_files_count files"
        else
            log_backup_result "Config Backup Verification" "FAIL" "Configuration backup is empty"
            ((verification_failures++))
        fi
    else
        log_backup_result "Config Backup Verification" "FAIL" "Configuration backup directory not found"
        ((verification_failures++))
    fi
    
    # Calculate total backup size
    local total_backup_size
    if total_backup_size=$(du -sb "$BACKUP_DIR" 2>/dev/null | cut -f1); then
        local backup_size_mb=$((total_backup_size / 1024 / 1024))
        log_backup_result "Total Backup Size" "SUCCESS" "Total backup size: ${backup_size_mb}MB" "$BACKUP_DIR" "$total_backup_size"
    else
        log_backup_result "Total Backup Size" "WARNING" "Could not calculate total backup size"
    fi
    
    return $verification_failures
}

# Test backup restoration
test_backup_restoration() {
    echo -e "${BLUE}Testing Backup Restoration...${NC}"
    
    local test_dir="$BACKUP_DIR/restoration-test"
    mkdir -p "$test_dir"
    
    # Test database backup restoration (schema only for speed)
    local schema_backup_file="$BACKUP_DIR/database-schema.sql"
    if [[ -f "$schema_backup_file" ]]; then
        local test_db_name="test_restoration_$(date +%s)"
        
        # Create test database
        if db_exec createdb -U "$DB_USER" "$test_db_name" 2>/dev/null; then
            
            # Test restoration
            if db_exec psql -U "$DB_USER" -d "$test_db_name" < "$schema_backup_file" >/dev/null 2>&1; then
                log_backup_result "DB Restoration Test" "SUCCESS" "Database restoration test passed"
                
                # Cleanup test database
                db_exec dropdb -U "$DB_USER" "$test_db_name" 2>/dev/null || true
            else
                log_backup_result "DB Restoration Test" "FAIL" "Database restoration test failed"
                db_exec dropdb -U "$DB_USER" "$test_db_name" 2>/dev/null || true
                return 1
            fi
        else
            log_backup_result "DB Restoration Test" "FAIL" "Could not create test database"
            return 1
        fi
    else
        log_backup_result "DB Restoration Test" "WARNING" "Schema backup not available for restoration test"
    fi
    
    # Test code backup extraction
    local code_backup_file="$BACKUP_DIR/application-code.tar.gz"
    if [[ -f "$code_backup_file" ]]; then
        local test_extract_dir="$test_dir/code-test"
        
        if tar -xzf "$code_backup_file" -C "$test_extract_dir" --strip-components=0 2>/dev/null; then
            # Check if key files were extracted
            if [[ -f "$test_extract_dir/gis_data_platform/api/manage.py" ]]; then
                log_backup_result "Code Restoration Test" "SUCCESS" "Code backup extraction test passed"
            else
                log_backup_result "Code Restoration Test" "FAIL" "Code backup missing essential files"
                return 1
            fi
        else
            log_backup_result "Code Restoration Test" "FAIL" "Code backup extraction test failed"
            return 1
        fi
    else
        log_backup_result "Code Restoration Test" "FAIL" "Code backup not available for restoration test"
        return 1
    fi
    
    # Cleanup test directory
    rm -rf "$test_dir"
    
    return 0
}

# Generate backup documentation
generate_backup_documentation() {
    echo -e "${BLUE}Generating Backup Documentation...${NC}"
    
    local doc_file="$BACKUP_DIR/README.md"
    local recovery_script="$BACKUP_DIR/restore-backup.sh"
    
    # Generate README documentation
    cat > "$doc_file" << EOF
# Database Normalisation Deployment - Backup Documentation

**Backup Created:** $(date '+%Y-%m-%d %H:%M:%S')  
**Backup ID:** backup-$TIMESTAMP  
**Backup Directory:** $BACKUP_DIR  

## Backup Contents

### Database Backup
- **File:** database-backup.sql.gz
- **Type:** Complete PostgreSQL dump with data
- **Size:** $(stat -f%z "$BACKUP_DIR/database-backup.sql.gz" 2>/dev/null | numfmt --to=iec 2>/dev/null || echo "Unknown")

### Configuration Backup  
- **Directory:** configuration/
- **Contents:** Docker Compose, environment files, application settings
- **Files:** $(find "$BACKUP_DIR/configuration" -type f | wc -l) files

### Application Code Backup
- **File:** application-code.tar.gz  
- **Contents:** Complete application source code
- **Size:** $(stat -f%z "$BACKUP_DIR/application-code.tar.gz" 2>/dev/null | numfmt --to=iec 2>/dev/null || echo "Unknown")

### Docker State Backup
- **Directory:** docker-state/
- **Contents:** Container configurations, volumes, images list
- **Purpose:** Restore Docker environment state

## Recovery Procedures

### Database Recovery
1. Stop the application services
2. Extract database backup: \`gunzip database-backup.sql.gz\`
3. Restore database: \`psql -U $DB_USER -d $DB_NAME < database-backup.sql\`

### Application Recovery  
1. Extract code backup: \`tar -xzf application-code.tar.gz\`
2. Copy configuration files from configuration/ directory
3. Restart services with restored configuration

### Complete System Recovery
Execute the restoration script: \`bash restore-backup.sh\`

## Verification

- **Database Backup:** ✓ Verified and tested
- **Code Backup:** ✓ Verified and tested  
- **Configuration:** ✓ Complete
- **Total Size:** $(du -sh "$BACKUP_DIR" 2>/dev/null | cut -f1 || echo "Unknown")

## Important Notes

- This backup was created before database normalisation deployment
- Contains legacy wide table structure
- Use for rollback if deployment fails
- Keep backup for at least 4 weeks after successful deployment

## Contact Information

- **Deployment Team:** [Contact Information]
- **Emergency Contact:** [Emergency Information]

EOF

    # Generate restoration script
    cat > "$recovery_script" << 'EOF'
#!/bin/bash

# Database Normalisation Backup Restoration Script
# Auto-generated during backup creation

set -euo pipefail

BACKUP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="${PROJECT_ROOT:-}"

echo "=========================================="
echo "DATABASE NORMALISATION BACKUP RESTORATION"
echo "=========================================="
echo "Backup Directory: $BACKUP_DIR"
echo "Restoration Time: $(date '+%Y-%m-%d %H:%M:%S')"
echo "=========================================="

if [[ -z "$PROJECT_ROOT" ]]; then
    echo "ERROR: PROJECT_ROOT environment variable not set"
    echo "Please set PROJECT_ROOT to your project directory"
    exit 1
fi

echo "Step 1: Stopping services..."
cd "$PROJECT_ROOT"
compose_exec down

echo "Step 2: Restoring database..."
if [[ -f "$BACKUP_DIR/database-backup.sql.gz" ]]; then
    gunzip -c "$BACKUP_DIR/database-backup.sql.gz" | db_exec psql -U "$DB_USER" -d "$DB_NAME"
    echo "✓ Database restored"
else
    echo "✗ Database backup not found"
    exit 1
fi

echo "Step 3: Restoring configuration..."
if [[ -d "$BACKUP_DIR/configuration" ]]; then
    cp -r "$BACKUP_DIR/configuration/"* "$PROJECT_ROOT/"
    echo "✓ Configuration restored"
else
    echo "⚠ Configuration backup not found"
fi

echo "Step 4: Starting services..."
compose_exec up -d

echo "=========================================="
echo "RESTORATION COMPLETED"
echo "=========================================="
echo "Please verify system functionality"
echo "Check logs: compose_exec logs"
EOF

    chmod +x "$recovery_script"
    
    log_backup_result "Backup Documentation" "SUCCESS" "Backup documentation and recovery scripts created"
    
    return 0
}

# Create recovery point metadata
create_recovery_point() {
    echo -e "${BLUE}Creating Recovery Point Metadata...${NC}"
    
    local recovery_point_file="$BACKUP_DIR/recovery-point.json"
    
    # Gather system state information
    local system_state="{
        \"backup_id\": \"backup-$TIMESTAMP\",
        \"backup_timestamp\": \"$(date -Iseconds)\",
        \"project_root\": \"$PROJECT_ROOT\",
        \"backup_directory\": \"$BACKUP_DIR\",
        \"git_commit\": \"$(cd "$PROJECT_ROOT" && git rev-parse HEAD 2>/dev/null || echo 'unknown')\",
        \"git_branch\": \"$(cd "$PROJECT_ROOT" && git branch --show-current 2>/dev/null || echo 'unknown')\",
        \"docker_compose_services\": $(cd "$PROJECT_ROOT" && compose_exec ps --format json 2>/dev/null | jq -s . || echo '[]'),
        \"database_size\": \"$(db_exec psql -U "$DB_USER" -d "$DB_NAME" -t -c "SELECT pg_size_pretty(pg_database_size('$DB_NAME'));" 2>/dev/null | xargs || echo 'unknown')\",
        \"backup_operations\": {
            \"total\": $backup_operations,
            \"successes\": $backup_successes,  
            \"failures\": $backup_failures
        }
    }"
    
    echo "$system_state" | jq . > "$recovery_point_file"
    
    log_backup_result "Recovery Point" "SUCCESS" "Recovery point metadata created" "$recovery_point_file"
    
    return 0
}

# Generate backup summary report
generate_backup_summary() {
    echo -e "${BLUE}Generating Backup Summary...${NC}"
    
    local duration=$(($(date +%s) - phase_start_time))
    
    # Use common helper to update phase summary with duration_seconds
    update_phase_summary "$BACKUP_RESULTS" "$backup_operations" "$backup_successes" "$backup_failures" "$duration"
    
    local success_rate=0
    if [[ $backup_operations -gt 0 ]]; then
        success_rate=$(( (backup_successes * 100) / backup_operations ))
    fi
    
    log_backup_result "Backup Summary" "SUCCESS" "Phase 2 backup completed" "Success rate: ${success_rate}%"
    
    return 0
}

# Main execution
main() {
    local phase_start_time=$(date +%s)
    echo "Starting Phase 2: Backup Creation"
    echo
    
    # Initialize results file
    create_phase_result "2" "operations" "$BACKUP_RESULTS"
    
    # Execute backup operations
    validate_backup_prerequisites || {
        echo -e "${RED}✗ PHASE 2 FAILED: Backup prerequisites not met${NC}"
        exit 1
    }
    
    backup_database || {
        echo -e "${RED}✗ PHASE 2 FAILED: Database backup failed${NC}"
        exit 1
    }
    
    backup_configuration || {
        echo -e "${RED}✗ PHASE 2 FAILED: Configuration backup failed${NC}"
        exit 1
    }
    
    backup_application_code || {
        echo -e "${RED}✗ PHASE 2 FAILED: Application code backup failed${NC}"
        exit 1
    }
    
    backup_docker_state || true  # Non-critical
    
    verify_backups || {
        echo -e "${RED}✗ PHASE 2 FAILED: Backup verification failed${NC}"
        exit 1
    }
    
    test_backup_restoration || {
        echo -e "${RED}✗ PHASE 2 FAILED: Backup restoration test failed${NC}"
        exit 1
    }
    
    generate_backup_documentation || true
    create_recovery_point || true
    generate_backup_summary || true
    
    # Calculate execution time
    local phase_end_time=$(date +%s)
    local duration=$((phase_end_time - phase_start_time))
    local minutes=$((duration / 60))
    local seconds=$((duration % 60))
    
    echo
    echo "================================================="
    echo "PHASE 2 BACKUP SUMMARY"
    echo "================================================="
    echo "End Time: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "Duration: ${minutes}m ${seconds}s"
    echo "Backup Directory: $BACKUP_DIR"
    echo "Total Operations: $backup_operations"
    echo -e "${GREEN}Successes: $backup_successes${NC}"
    echo -e "${RED}Failures: $backup_failures${NC}"
    
    if [[ $backup_failures -eq 0 ]]; then
        echo
        echo -e "${GREEN}✓ PHASE 2 COMPLETED SUCCESSFULLY${NC}"
        echo -e "${BLUE}➤ All backups created and verified${NC}"
        echo -e "${BLUE}➤ Ready to proceed to Phase 3: Database Migration${NC}"
    else
        echo
        echo -e "${RED}✗ PHASE 2 COMPLETED WITH FAILURES${NC}"
        echo -e "${YELLOW}⚠ Review backup failures before proceeding${NC}"
    fi
    
    echo
    echo "Backup Results: $BACKUP_RESULTS"
    echo "Phase Log: $PHASE_LOG"
    echo "Recovery Documentation: $BACKUP_DIR/README.md"
    echo "Recovery Script: $BACKUP_DIR/restore-backup.sh"
    echo "================================================="
    
    # Exit with appropriate code
    if [[ $backup_failures -gt 0 ]]; then
        exit 1
    else
        exit 0
    fi
}

# Script execution
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi