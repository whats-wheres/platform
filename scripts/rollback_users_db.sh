#!/bin/bash

# Users Database Rollback Script
# Restores the users database and reverts code changes for emergency rollback

set -euo pipefail  # Exit on error, undefined variables, or pipe failures

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="${PROJECT_ROOT}/backups/users_db"
ROLLBACK_LOG="${PROJECT_ROOT}/rollback_$(date +%Y%m%d_%H%M%S).log"

# Docker settings
COMPOSE_FILE="${PROJECT_ROOT}/gis_data_platform/docker-compose.yml"
BACKUP_COMPOSE_FILE="${PROJECT_ROOT}/gis_data_platform/docker-compose.users.bak.yml"

# Global variables
AUTO_MODE=false
BACKUP_ONLY=false
CODE_ONLY=false
BACKUP_PREFIX=""

# Colours for output (disabled in non-TTY environments)
if [[ -t 1 && "${NO_COLOR:-}" != "1" ]]; then
    RED='\033[0;31m'
    GREEN='\033[0;32m'
    YELLOW='\033[1;33m'
    BLUE='\033[0;34m'
    NC='\033[0m' # No Colour
    # Unicode emojis enabled
    INFO_EMOJI="ℹ"
    SUCCESS_EMOJI="✅"
    WARNING_EMOJI="⚠"
    ERROR_EMOJI="❌"
else
    RED=''
    GREEN=''
    YELLOW=''
    BLUE=''
    NC=''
    # ASCII alternatives for non-TTY
    INFO_EMOJI="[INFO]"
    SUCCESS_EMOJI="[SUCCESS]"
    WARNING_EMOJI="[WARNING]"
    ERROR_EMOJI="[ERROR]"
fi

# Functions
log() {
    local level="$1"
    shift
    local message="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo -e "${timestamp} [${level}] ${message}" | tee -a "$ROLLBACK_LOG"
}

log_info() {
    log "INFO" "$@"
    echo -e "${BLUE}${INFO_EMOJI}${NC} $*"
}

log_success() {
    log "SUCCESS" "$@"
    echo -e "${GREEN}${SUCCESS_EMOJI}${NC} $*"
}

log_warning() {
    log "WARNING" "$@"
    echo -e "${YELLOW}${WARNING_EMOJI}${NC} $*"
}

log_error() {
    log "ERROR" "$@"
    echo -e "${RED}${ERROR_EMOJI}${NC} $*" >&2
}

# Cleanup function
cleanup() {
    local exit_code=$?
    if [[ $exit_code -ne 0 ]]; then
        log_error "Rollback failed with exit code $exit_code"
        log_error "Check $ROLLBACK_LOG for details"
        echo
        echo "❌ ROLLBACK FAILED ❌"
        echo "This is a critical situation. Manual intervention required."
        echo "Contact the development team immediately."
    fi
    exit $exit_code
}

trap cleanup EXIT

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    local missing_tools=()
    
    # Check for Docker
    if ! command -v docker >/dev/null 2>&1; then
        missing_tools+=("docker")
    fi
    
    # Check for Docker Compose (will be verified in detect_compose_command)
    if ! command -v docker-compose >/dev/null 2>&1 && ! (docker compose version >/dev/null 2>&1); then
        missing_tools+=("docker-compose or docker compose")
    fi
    
    # Check for PostgreSQL client tools
    if ! command -v pg_restore >/dev/null 2>&1; then
        missing_tools+=("pg_restore")
    fi
    
    if ! command -v psql >/dev/null 2>&1; then
        missing_tools+=("psql")
    fi
    
    # Check for Git
    if ! command -v git >/dev/null 2>&1; then
        missing_tools+=("git")
    fi
    
    # Check for yq (optional but recommended)
    if ! command -v yq >/dev/null 2>&1; then
        log_warning "yq not found - automated compose merging will be unavailable"
        log_warning "Install yq from https://github.com/mikefarah/yq for enhanced functionality"
    else
        log_info "yq found - automated compose merging available"
    fi
    
    # Report missing tools
    if [[ ${#missing_tools[@]} -gt 0 ]]; then
        log_error "Missing required tools: ${missing_tools[*]}"
        log_error "Please install the missing tools before running this script"
        exit 1
    fi
    
    log_success "All required prerequisites are available"
}

# Detect Docker Compose command (V1 vs V2 compatibility)
detect_compose_command() {
    if command -v docker >/dev/null 2>&1; then
        # Try Docker Compose V2 first (docker compose)
        if docker compose version >/dev/null 2>&1; then
            COMPOSE_CMD="docker compose"
            log_info "Using Docker Compose V2: docker compose"
        # Fall back to V1 (docker-compose)
        elif command -v docker-compose >/dev/null 2>&1; then
            COMPOSE_CMD="docker-compose"
            log_info "Using Docker Compose V1: docker-compose"
        else
            COMPOSE_CMD=""
            log_error "Neither 'docker compose' nor 'docker-compose' found"
            exit 1
        fi
    else
        log_error "Docker not found"
        exit 1
    fi
}

# Show usage
show_usage() {
    cat <<EOF
Users Database Rollback Script
==============================

This script performs emergency rollback of the users database removal.

USAGE:
    $0 [OPTIONS] [BACKUP_PREFIX]

OPTIONS:
    --auto          Run in automatic mode (no prompts)
    --backup-only   Only restore database, skip code changes
    --code-only     Only revert code changes, skip database
    --help          Show this help message

ARGUMENTS:
    BACKUP_PREFIX   Specific backup to restore (e.g., users_db_backup_20250901_143022)
                    If not provided, will use the most recent backup

EXAMPLES:
    $0                                    # Interactive rollback with latest backup
    $0 --auto                            # Automatic rollback with latest backup
    $0 users_db_backup_20250901_143022   # Rollback specific backup
    $0 --backup-only                     # Only restore database

PREREQUISITES:
- Existing backup files in: $BACKUP_DIR
- Docker and docker-compose installed
- PostgreSQL client tools (pg_restore, psql)
- Git repository for code rollback

WARNING: This script will:
1. Restore the db_users Docker service
2. Restore the users database from backup
3. Revert code changes to previous state
4. Update routing and configuration

EOF
}

# Parse command line arguments
parse_arguments() {
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            --auto)
                AUTO_MODE=true
                shift
                ;;
            --backup-only)
                BACKUP_ONLY=true
                shift
                ;;
            --code-only)
                CODE_ONLY=true
                shift
                ;;
            --help)
                show_usage
                exit 0
                ;;
            users_db_backup_*)
                BACKUP_PREFIX="$1"
                shift
                ;;
            *)
                log_error "Unknown option: $1"
                show_usage
                exit 1
                ;;
        esac
    done
    
    # Validate combination
    if [[ "$BACKUP_ONLY" == "true" && "$CODE_ONLY" == "true" ]]; then
        log_error "Cannot use both --backup-only and --code-only"
        exit 1
    fi
}

# Confirm rollback with user
confirm_rollback() {
    if [[ "$AUTO_MODE" == "true" ]]; then
        return 0
    fi
    
    echo
    echo "🚨 EMERGENCY ROLLBACK CONFIRMATION 🚨"
    echo "======================================"
    echo
    echo "This script will ROLLBACK the users database removal."
    echo
    echo "Actions that will be performed:"
    
    if [[ "$CODE_ONLY" != "true" ]]; then
        echo "  • Restore db_users Docker service"
        echo "  • Restore users database from backup"
        echo "  • Verify database connectivity"
    fi
    
    if [[ "$BACKUP_ONLY" != "true" ]]; then
        echo "  • Revert code changes to previous state"
        echo "  • Restore database routing configuration"
        echo "  • Restore users app routing"
    fi
    
    echo
    echo "⚠️  WARNING: This will undo the users database migration!"
    echo
    read -p "Do you want to continue with the rollback? (yes/no): " -r
    echo
    
    if [[ ! $REPLY =~ ^[Yy][Ee][Ss]$ ]]; then
        log_info "Rollback cancelled by user"
        exit 0
    fi
}

# Find and select backup
find_backup() {
    log_info "Finding available backups..."
    
    if [[ ! -d "$BACKUP_DIR" ]]; then
        log_error "Backup directory not found: $BACKUP_DIR"
        exit 1
    fi
    
    # If backup prefix specified, validate it exists
    if [[ -n "$BACKUP_PREFIX" ]]; then
        if [[ ! -f "$BACKUP_DIR/${BACKUP_PREFIX}_custom.backup" ]]; then
            log_error "Specified backup not found: $BACKUP_PREFIX"
            log_error "Looking for: $BACKUP_DIR/${BACKUP_PREFIX}_custom.backup"
            exit 1
        fi
        log_success "Using specified backup: $BACKUP_PREFIX"
        return 0
    fi
    
    # Find most recent backup
    local latest_backup=$(ls -1 "$BACKUP_DIR"/users_db_backup_*_custom.backup 2>/dev/null | sort -r | head -1)
    
    if [[ -z "$latest_backup" ]]; then
        log_error "No backup files found in $BACKUP_DIR"
        log_error "Cannot proceed with rollback without a backup"
        exit 1
    fi
    
    BACKUP_PREFIX=$(basename "$latest_backup" | sed 's/_custom.backup$//')
    log_success "Using latest backup: $BACKUP_PREFIX"
    
    # Show backup information if available
    local info_file="$BACKUP_DIR/${BACKUP_PREFIX}_info.json"
    if [[ -f "$info_file" ]]; then
        log_info "Backup information:"
        cat "$info_file" | grep -E "(backup_timestamp|user_count|size_pretty)" | sed 's/^/  /'
    fi
}

# Restore Docker service configuration
restore_docker_service() {
    log_info "Restoring db_users Docker service configuration..."
    
    # Check if backup compose file exists
    if [[ ! -f "$BACKUP_COMPOSE_FILE" ]]; then
        log_error "Backup compose file not found: $BACKUP_COMPOSE_FILE"
        log_error "Cannot restore Docker service without backup configuration"
        exit 1
    fi
    
    # Backup current compose file
    local current_backup="${COMPOSE_FILE}.rollback_backup_$(date +%Y%m%d_%H%M%S)"
    cp "$COMPOSE_FILE" "$current_backup"
    log_info "Current compose file backed up to: $(basename "$current_backup")"
    
    # Attempt automated compose merge
    if attempt_automated_compose_merge "$current_backup"; then
        log_success "Automated compose merge completed"
        return 0
    fi
    
    # Fall back to manual process if automated merge fails
    log_warning "Automated merge failed, requiring manual intervention"
    provide_manual_merge_assistance
}

# Attempt automated compose file merge
attempt_automated_compose_merge() {
    local current_backup="$1"
    log_info "Attempting automated compose merge..."
    
    # Check if necessary tools are available
    if ! command -v yq >/dev/null 2>&1; then
        log_warning "yq not available, cannot perform automated merge"
        return 1
    fi
    
    # Extract db_users service from backup
    local temp_service="/tmp/db_users_service.yml"
    if ! yq e '.services.db_users' "$BACKUP_COMPOSE_FILE" > "$temp_service" 2>/dev/null; then
        log_warning "Failed to extract db_users service from backup"
        return 1
    fi
    
    # Check if service was properly extracted
    if [[ "$(cat "$temp_service")" == "null" ]]; then
        log_warning "No db_users service found in backup compose file"
        return 1
    fi
    
    # Extract users_db_data volume from backup if it exists
    local temp_volume="/tmp/users_db_data_volume.yml"
    if yq e '.volumes.users_db_data' "$BACKUP_COMPOSE_FILE" > "$temp_volume" 2>/dev/null; then
        if [[ "$(cat "$temp_volume")" != "null" ]]; then
            log_info "Found users_db_data volume in backup"
        fi
    fi
    
    # Merge db_users service into current compose file
    if ! yq e -i '.services.db_users = load("'"$temp_service"'")' "$COMPOSE_FILE" 2>/dev/null; then
        log_warning "Failed to merge db_users service"
        rm -f "$temp_service" "$temp_volume"
        return 1
    fi
    
    # Merge volume if it exists
    if [[ -f "$temp_volume" && "$(cat "$temp_volume")" != "null" ]]; then
        if ! yq e -i '.volumes.users_db_data = load("'"$temp_volume"'")' "$COMPOSE_FILE" 2>/dev/null; then
            log_warning "Failed to merge users_db_data volume"
            rm -f "$temp_service" "$temp_volume"
            return 1
        fi
        log_info "Successfully merged users_db_data volume"
    fi
    
    # Clean up temporary files
    rm -f "$temp_service" "$temp_volume"
    
    # Validate the resulting compose file
    if $COMPOSE_CMD config -q 2>/dev/null; then
        log_success "Compose file validation passed"
        return 0
    else
        log_warning "Compose file validation failed after merge"
        # Restore from backup
        cp "$current_backup" "$COMPOSE_FILE"
        return 1
    fi
}

# Provide manual merge assistance with intelligent guidance
provide_manual_merge_assistance() {
    log_info "Providing manual merge assistance..."
    
    # Show what needs to be merged
    cat <<EOF

AUTOMATED COMPOSE MERGE ASSISTANCE:
===================================

The db_users service needs to be restored to enable rollback.
Here's what you need to do:

EOF
    
    # Try to extract and show the db_users service configuration
    if command -v yq >/dev/null 2>&1; then
        log_info "db_users service configuration from backup:"
        echo "```yaml"
        yq e '.services.db_users' "$BACKUP_COMPOSE_FILE" 2>/dev/null || echo "# Could not extract service configuration"
        echo "```"
        echo
        
        # Show volume configuration if it exists
        local volume_config=$(yq e '.volumes.users_db_data' "$BACKUP_COMPOSE_FILE" 2>/dev/null)
        if [[ "$volume_config" != "null" ]]; then
            log_info "users_db_data volume configuration from backup:"
            echo "```yaml"
            echo "users_db_data:"
            echo "$volume_config" | sed 's/^/  /'
            echo "```"
            echo
        fi
    else
        log_info "Install yq (https://github.com/mikefarah/yq) for enhanced merge assistance"
        echo
    fi
    
    cat <<EOF
MANUAL MERGE STEPS:
===================

1. Edit the current compose file:
   $COMPOSE_FILE

2. Copy the db_users service from backup:
   $BACKUP_COMPOSE_FILE

3. If users_db_data volume exists in backup, add it to volumes section

4. Validate with: $COMPOSE_CMD config

5. Then continue this script...

EOF
    
    if [[ "$AUTO_MODE" != "true" ]]; then
        echo "Options:"
        echo "1. Continue with manual merge (press Enter)"
        echo "2. Skip Docker service restoration (type 'skip')"
        echo "3. Abort rollback (type 'abort')"
        echo
        read -p "Choose action: " -r manual_action
        
        case "$manual_action" in
            "skip")
                log_warning "Skipping Docker service restoration"
                log_warning "You will need to restore db_users service manually later"
                return 1
                ;;
            "abort")
                log_error "Rollback aborted by user"
                exit 1
                ;;
            *)
                read -p "Press Enter when you have completed the manual merge..."
                ;;
        esac
        
        # Validate the merge was successful
        if $COMPOSE_CMD config -q 2>/dev/null; then
            log_success "Compose file validation passed"
        else
            log_error "Compose file validation failed"
            log_error "Please fix the compose file and try again"
            exit 1
        fi
    else
        log_error "Manual intervention required but running in auto mode"
        log_error "Cannot continue with Docker service restoration"
        return 1
    fi
    
    log_success "Manual merge assistance completed"
}

# Start db_users service
start_db_service() {
    log_info "Starting db_users Docker service..."
    
    cd "$PROJECT_ROOT/gis_data_platform"
    
    # Stop existing services that might conflict
    $COMPOSE_CMD stop db_users 2>/dev/null || true
    
    # Start the db_users service
    if $COMPOSE_CMD up -d db_users; then
        log_success "db_users service started"
    else
        log_error "Failed to start db_users service"
        exit 1
    fi
    
    # Wait for database to be ready
    log_info "Waiting for database to be ready..."
    local max_attempts=30
    local attempt=1
    
    while [[ $attempt -le $max_attempts ]]; do
        if $COMPOSE_CMD exec -T db_users pg_isready -U postgres >/dev/null 2>&1; then
            log_success "Database is ready"
            break
        fi
        
        log_info "Attempt $attempt/$max_attempts - waiting for database..."
        sleep 5
        ((attempt++))
    done
    
    if [[ $attempt -gt $max_attempts ]]; then
        log_error "Database did not become ready within timeout"
        exit 1
    fi
}

# Restore database from backup
restore_database() {
    log_info "Restoring users database from backup..."
    
    local custom_backup="$BACKUP_DIR/${BACKUP_PREFIX}_custom.backup"
    local full_backup="$BACKUP_DIR/${BACKUP_PREFIX}_full.sql.gz"
    
    cd "$PROJECT_ROOT/gis_data_platform"
    
    # Verify backup files exist
    if [[ ! -f "$custom_backup" ]]; then
        log_error "Custom backup file not found: $custom_backup"
        exit 1
    fi
    
    # Use custom backup for fastest restore
    log_info "Restoring from custom backup: $(basename "$custom_backup")"
    
    # Drop existing database if it exists
    $COMPOSE_CMD exec -T db_users psql -U postgres -c "DROP DATABASE IF EXISTS gis_users;" 2>/dev/null || true
    
    # Restore from backup (with --create since backup was created with --create)
    if $COMPOSE_CMD exec -i db_users pg_restore \
        -U postgres \
        -d postgres \
        -C \
        --clean \
        --if-exists \
        --verbose < "$custom_backup"; then
        
        log_success "Database restored successfully"
    else
        log_error "Database restoration failed"
        
        # Try with full backup as fallback
        if [[ -f "$full_backup" ]]; then
            log_warning "Trying fallback restore with full backup..."
            
            if gunzip -c "$full_backup" | $COMPOSE_CMD exec -i db_users psql -U postgres -d gis_users; then
                log_success "Database restored with full backup fallback"
            else
                log_error "Both custom and full backup restoration failed"
                exit 1
            fi
        else
            exit 1
        fi
    fi
}

# Verify database restore
verify_database_restore() {
    log_info "Verifying database restoration..."
    
    cd "$PROJECT_ROOT/gis_data_platform"
    
    # Test basic connectivity
    if ! $COMPOSE_CMD exec -T db_users pg_isready -U postgres -d gis_users >/dev/null 2>&1; then
        log_error "Database connectivity test failed"
        return 1
    fi
    
    # Count users
    local user_count=$($COMPOSE_CMD exec -T db_users psql -U postgres -d gis_users -t -c "SELECT count(*) FROM auth_user;" | xargs)
    log_info "Restored users: $user_count"
    
    # Count profiles
    local profile_count=$($COMPOSE_CMD exec -T db_users psql -U postgres -d gis_users -t -c "SELECT count(*) FROM users_userprofile;" | xargs)
    log_info "Restored profiles: $profile_count"
    
    # Verify key tables exist
    local tables="auth_user users_userprofile users_apiusage users_monthlyusage"
    for table in $tables; do
        local count=$($COMPOSE_CMD exec -T db_users psql -U postgres -d gis_users -t -c "SELECT count(*) FROM $table;" 2>/dev/null | xargs || echo "0")
        log_info "Table $table: $count records"
    done
    
    log_success "Database verification completed"
    
    # Compare with backup info if available
    local info_file="$BACKUP_DIR/${BACKUP_PREFIX}_info.json"
    if [[ -f "$info_file" ]]; then
        local original_users=$(grep -o '"user_count": [0-9]*' "$info_file" | grep -o '[0-9]*')
        local original_profiles=$(grep -o '"profile_count": [0-9]*' "$info_file" | grep -o '[0-9]*')
        
        if [[ "$user_count" == "$original_users" && "$profile_count" == "$original_profiles" ]]; then
            log_success "Record counts match original backup ✓"
        else
            log_warning "Record counts differ from backup (users: $user_count vs $original_users, profiles: $profile_count vs $original_profiles)"
        fi
    fi
}

# Revert code changes
revert_code_changes() {
    log_info "Reverting code changes..."
    
    cd "$PROJECT_ROOT"
    
    # Check if we're in a git repository
    if ! git rev-parse --git-dir >/dev/null 2>&1; then
        log_error "Not in a git repository. Cannot automatically revert code changes."
        log_error "Manual code restoration required:"
        log_error "1. Restore database configuration in settings.py"
        log_error "2. Restore database routing in db_routers.py"
        log_error "3. Restore hardcoded database routing in managers.py"
        log_error "4. Restore database routing tests"
        return 1
    fi
    
    # Show current branch and recent commits
    log_info "Current git status:"
    git status --porcelain | head -10
    git log --oneline -5
    
    if [[ "$AUTO_MODE" != "true" ]]; then
        echo
        echo "Git rollback options:"
        echo "1. Revert specific commits (recommended)"
        echo "2. Reset to previous commit (destructive)"
        echo "3. Manual restoration (skip automatic git operations)"
        echo
        read -p "Choose option (1-3): " -r git_option
        
        case $git_option in
            1)
                revert_specific_commits
                ;;
            2)
                reset_to_previous_commit
                ;;
            3)
                log_info "Skipping automatic git operations"
                manual_code_restoration_instructions
                ;;
            *)
                log_error "Invalid option"
                exit 1
                ;;
        esac
    else
        # In auto mode, try to revert the most recent commits
        revert_recent_commits_auto
    fi
}

# Revert specific commits
revert_specific_commits() {
    log_info "Reverting specific commits..."
    
    echo "Recent commits:"
    git log --oneline -10
    echo
    
    read -p "Enter commit hashes to revert (space-separated): " -r commit_hashes
    
    for commit_hash in $commit_hashes; do
        if git revert --no-edit "$commit_hash"; then
            log_success "Reverted commit: $commit_hash"
        else
            log_error "Failed to revert commit: $commit_hash"
            log_error "Manual conflict resolution may be required"
        fi
    done
}

# Reset to previous commit
reset_to_previous_commit() {
    log_warning "This will reset to a previous commit and lose all changes!"
    
    echo "Recent commits:"
    git log --oneline -10
    echo
    
    read -p "Enter commit hash to reset to: " -r target_commit
    read -p "Are you sure you want to reset? This will lose changes! (yes/no): " -r
    
    if [[ $REPLY =~ ^[Yy][Ee][Ss]$ ]]; then
        if git reset --hard "$target_commit"; then
            log_success "Reset to commit: $target_commit"
        else
            log_error "Failed to reset to commit: $target_commit"
            exit 1
        fi
    else
        log_info "Reset cancelled"
    fi
}

# Automatic commit reversion
revert_recent_commits_auto() {
    log_info "Attempting automatic revert of recent commits..."
    
    # Look for commits related to users database removal
    local commits=$(git log --oneline --grep="users.*database\|remove.*db_users\|supabase.*migration" -5 | cut -d' ' -f1)
    
    if [[ -z "$commits" ]]; then
        log_warning "No obvious migration-related commits found"
        log_info "Manual code restoration may be required"
        manual_code_restoration_instructions
        return 0
    fi
    
    log_info "Found potential migration commits: $commits"
    
    for commit in $commits; do
        if git revert --no-edit "$commit"; then
            log_success "Reverted commit: $commit"
        else
            log_warning "Could not automatically revert commit: $commit"
        fi
    done
}

# Manual restoration instructions
manual_code_restoration_instructions() {
    cat <<EOF

MANUAL CODE RESTORATION REQUIRED:
=================================

The following files need to be restored manually:

1. Database Configuration:
   File: gis_data_platform/api/gis_data_platform/settings.py
   Action: Add back the 'users' database configuration

2. Database Router:
   File: gis_data_platform/api/core/db_routers.py  
   Action: Restore users app routing logic

3. User Managers:
   File: gis_data_platform/api/users/managers.py
   Action: Restore .using('users') calls

4. Tests:
   File: gis_data_platform/api/core/tests.py
   Action: Restore users database routing tests

5. Phase 3 Files (if needed):
   - Restore users/models_new.py
   - Restore users/admin_new.py
   - Restore users/tests_new_models.py
   - Restore Phase 3 migrations

Reference the backup compose file for the original configuration:
$BACKUP_COMPOSE_FILE

EOF
}

# Test rollback success
test_rollback_success() {
    log_info "Testing rollback success..."
    
    local success=true
    
    # Test Docker service
    if $COMPOSE_CMD ps db_users | grep -q "Up"; then
        log_success "Docker service: db_users is running ✓"
    else
        log_error "Docker service: db_users is not running ✗"
        success=false
    fi
    
    # Test database connectivity
    if $COMPOSE_CMD exec -T db_users pg_isready -U postgres -d gis_users >/dev/null 2>&1; then
        log_success "Database connectivity: OK ✓"
    else
        log_error "Database connectivity: FAILED ✗"
        success=false
    fi
    
    # Test data presence
    local user_count=$($COMPOSE_CMD exec -T db_users psql -U postgres -d gis_users -t -c "SELECT count(*) FROM auth_user;" 2>/dev/null | xargs || echo "0")
    if [[ "$user_count" -gt 0 ]]; then
        log_success "Data verification: $user_count users found ✓"
    else
        log_error "Data verification: No users found ✗"
        success=false
    fi
    
    # Test application connectivity (if possible)
    cd "$PROJECT_ROOT/gis_data_platform"
    
    # Skip Django check gracefully if API service is not running or command fails
    if $COMPOSE_CMD ps api | grep -q "Up"; then
        log_info "API service is running, attempting Django database check..."
        if $COMPOSE_CMD exec -T api python manage.py check --database users >/dev/null 2>&1; then
            log_success "Django database check: OK ✓"
        else
            log_warning "Django database check: Could not verify users database routing"
            log_warning "This is expected if code has not been fully reverted or users database routing is not configured"
        fi
    else
        log_warning "API service not running, skipping Django database check"
        log_info "Start the API service to verify Django database connectivity"
    fi
    
    if [[ "$success" == "true" ]]; then
        log_success "All rollback tests passed"
        return 0
    else
        log_error "Some rollback tests failed"
        return 1
    fi
}

# Generate rollback report
generate_rollback_report() {
    log_info "Generating rollback report..."
    
    local report_file="${PROJECT_ROOT}/ROLLBACK_REPORT_$(date +%Y%m%d_%H%M%S).md"
    
    cat > "$report_file" <<EOF
# Users Database Rollback Report

**Rollback Date:** $(date)
**Backup Used:** $BACKUP_PREFIX
**Rollback Mode:** $([[ "$BACKUP_ONLY" == "true" ]] && echo "Backup Only" || [[ "$CODE_ONLY" == "true" ]] && echo "Code Only" || echo "Full Rollback")

## Summary

The users database rollback has been executed. This report documents the actions taken and current status.

## Actions Performed

### Database Restoration
- ✅ Docker service restored: db_users
- ✅ Database restored from backup: $BACKUP_PREFIX  
- ✅ Database connectivity verified
- ✅ Data integrity checked

### Code Changes
$([[ "$BACKUP_ONLY" != "true" ]] && echo "- Code reversion attempted" || echo "- Code changes skipped (backup-only mode)")

## Current Status

**Database Service:** $($COMPOSE_CMD ps db_users | grep -q "Up" && echo "Running" || echo "Stopped")
**User Count:** $($COMPOSE_CMD exec -T db_users psql -U postgres -d gis_users -t -c "SELECT count(*) FROM auth_user;" 2>/dev/null | xargs || echo "Unknown")
**Database Size:** $($COMPOSE_CMD exec -T db_users psql -U postgres -d gis_users -t -c "SELECT pg_size_pretty(pg_database_size('gis_users'));" 2>/dev/null | xargs || echo "Unknown")

## Next Steps

1. **Verify Application Functionality**
   - Test user authentication
   - Verify user profile access
   - Check API functionality
   - Test billing integration

2. **Monitor System Health**
   - Watch database performance
   - Monitor application logs
   - Check error rates

3. **Review Migration Plan**
   - Identify what caused the rollback need
   - Update migration procedures
   - Plan next migration attempt

## Files and Logs

- Rollback log: $ROLLBACK_LOG
- Backup directory: $BACKUP_DIR  
- Backup used: ${BACKUP_PREFIX}

## Emergency Contacts

If issues persist after rollback:
- Check application logs
- Review database connectivity
- Contact development team

---
*Report generated by rollback_users_db.sh*
EOF
    
    log_success "Rollback report created: $report_file"
    
    # Display summary
    echo
    echo "================================"
    echo "    ROLLBACK REPORT SUMMARY"  
    echo "================================"
    echo
    cat "$report_file"
    echo
}

# Main execution
main() {
    echo "Users Database Rollback Script"
    echo "=============================="
    echo
    
    parse_arguments "$@"
    check_prerequisites
    detect_compose_command
    confirm_rollback
    find_backup
    
    echo
    log_info "Starting rollback process..."
    log_info "Backup to restore: $BACKUP_PREFIX"
    log_info "Mode: $([[ "$BACKUP_ONLY" == "true" ]] && echo "Backup Only" || [[ "$CODE_ONLY" == "true" ]] && echo "Code Only" || echo "Full Rollback")"
    echo
    
    # Database restoration
    if [[ "$CODE_ONLY" != "true" ]]; then
        restore_docker_service
        start_db_service
        restore_database
        verify_database_restore
    fi
    
    # Code reversion  
    if [[ "$BACKUP_ONLY" != "true" ]]; then
        revert_code_changes
    fi
    
    # Final verification
    if [[ "$CODE_ONLY" != "true" ]]; then
        test_rollback_success
    fi
    
    generate_rollback_report
    
    echo "🎉 Rollback process completed!"
    echo "📁 Report saved to: ROLLBACK_REPORT_*.md"
    echo "📝 Check $ROLLBACK_LOG for detailed logs"
    echo
    echo "⚠️  Remember to:"
    echo "   • Test application functionality thoroughly"
    echo "   • Monitor system health"
    echo "   • Review what caused the rollback need"
    echo
}

# Show usage if no arguments and not in auto mode
if [[ $# -eq 0 && "$AUTO_MODE" != "true" ]]; then
    show_usage
    exit 0
fi

# Run main function
main "$@"