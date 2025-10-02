#!/bin/bash

# Users Database Backup Script
# Creates complete backup of users database before removal/migration

set -euo pipefail  # Exit on error, undefined variables, or pipe failures

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="${PROJECT_ROOT}/backups/users_db"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_PREFIX="users_db_backup_${TIMESTAMP}"

# Database connection settings (from environment or defaults)
USERS_DB_HOST="${USERS_DB_HOST:-db_users}"
USERS_DB_PORT="${USERS_DB_PORT:-5432}"
USERS_DB_USER="${USERS_DB_USER:-postgres}"
USERS_DB_PASSWORD="${USERS_DB_PASSWORD:-postgres}"
USERS_DB_NAME="${USERS_DB_NAME:-gis_users}"

# Backup retention settings
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
MAX_BACKUPS="${MAX_BACKUP_COUNT:-10}"

# Logging
LOG_FILE="${BACKUP_DIR}/backup.log"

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
    echo -e "${timestamp} [${level}] ${message}" | tee -a "$LOG_FILE"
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

# Cleanup function for script exit
cleanup() {
    local exit_code=$?
    if [[ $exit_code -ne 0 ]]; then
        log_error "Backup script failed with exit code $exit_code"
    fi
    exit $exit_code
}

trap cleanup EXIT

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
            log_warning "Neither 'docker compose' nor 'docker-compose' found"
        fi
    else
        COMPOSE_CMD=""
        log_warning "Docker not found"
    fi
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    local missing_tools=()
    
    # Check for PostgreSQL client tools
    if ! command -v pg_dump >/dev/null 2>&1; then
        missing_tools+=("pg_dump")
    fi
    
    if ! command -v pg_isready >/dev/null 2>&1; then
        missing_tools+=("pg_isready")
    fi
    
    if ! command -v psql >/dev/null 2>&1; then
        missing_tools+=("psql")
    fi
    
    # Report missing tools
    if [[ ${#missing_tools[@]} -gt 0 ]]; then
        log_error "Missing required PostgreSQL client tools: ${missing_tools[*]}"
        log_error "Please install PostgreSQL client tools before running this script"
        exit 1
    fi
    
    # Detect Docker Compose version
    detect_compose_command
    
    # Check if Docker is running and container exists
    if [[ -n "$COMPOSE_CMD" ]]; then
        # Get container name using detected compose command
        local container_name=$($COMPOSE_CMD ps -q db_users 2>/dev/null)
        
        if [[ -n "$container_name" ]]; then
            log_info "Found Docker container for db_users: $container_name"
            
            # Check if port is published to host
            local published_port=$(docker port "$container_name" 5432/tcp 2>/dev/null | cut -d':' -f2)
            
            if [[ -n "$published_port" ]]; then
                log_info "Using host port mapping: localhost:$published_port"
                USERS_DB_HOST="localhost"
                USERS_DB_PORT="$published_port"
                USE_DOCKER_EXEC=false
            else
                log_info "No host port published, will use docker exec fallback"
                DOCKER_CONTAINER_NAME="$container_name"
                USE_DOCKER_EXEC=true
            fi
        else
            log_warning "Docker container for db_users not found, using provided host settings"
            USE_DOCKER_EXEC=false
            
            # Additional warning if still using default db_users hostname
            if [[ "$USERS_DB_HOST" == "db_users" ]]; then
                log_warning "USERS_DB_HOST still set to default 'db_users' but no container found"
                log_warning "Consider setting USERS_DB_HOST and USERS_DB_PORT environment variables for external databases"
                log_warning "Example: export USERS_DB_HOST=localhost USERS_DB_PORT=5433"
            fi
        fi
    else
        log_info "Docker/docker-compose not available, using provided host settings"
        USE_DOCKER_EXEC=false
    fi
    
    log_success "Prerequisites check completed"
}

# Create backup directory
create_backup_directory() {
    log_info "Creating backup directory: $BACKUP_DIR"
    mkdir -p "$BACKUP_DIR"
    
    # Create log file
    touch "$LOG_FILE"
    
    log_success "Backup directory created"
}

# Test database connectivity
test_database_connection() {
    log_info "Testing database connectivity..."
    
    export PGPASSWORD="$USERS_DB_PASSWORD"
    
    if ! pg_isready -h "$USERS_DB_HOST" -p "$USERS_DB_PORT" -U "$USERS_DB_USER" -d "$USERS_DB_NAME" >/dev/null 2>&1; then
        log_error "Cannot connect to users database at $USERS_DB_HOST:$USERS_DB_PORT"
        log_error "Please ensure the database is running and accessible"
        return 1
    fi
    
    log_success "Database connection successful"
}

# Get database information
get_database_info() {
    log_info "Gathering database information..."
    
    export PGPASSWORD="$USERS_DB_PASSWORD"
    
    # Get database size
    local db_size=$(psql -h "$USERS_DB_HOST" -p "$USERS_DB_PORT" -U "$USERS_DB_USER" -d "$USERS_DB_NAME" -t -c "SELECT pg_size_pretty(pg_database_size('$USERS_DB_NAME'));" 2>/dev/null | xargs)
    
    # Get table count
    local table_count=$(psql -h "$USERS_DB_HOST" -p "$USERS_DB_PORT" -U "$USERS_DB_USER" -d "$USERS_DB_NAME" -t -c "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';" 2>/dev/null | xargs)
    
    # Get record counts for key tables
    local user_count=$(psql -h "$USERS_DB_HOST" -p "$USERS_DB_PORT" -U "$USERS_DB_USER" -d "$USERS_DB_NAME" -t -c "SELECT count(*) FROM auth_user;" 2>/dev/null | xargs)
    local profile_count=$(psql -h "$USERS_DB_HOST" -p "$USERS_DB_PORT" -U "$USERS_DB_USER" -d "$USERS_DB_NAME" -t -c "SELECT count(*) FROM users_userprofile;" 2>/dev/null | xargs)
    
    log_info "Database size: $db_size"
    log_info "Tables: $table_count"
    log_info "Users: $user_count"
    log_info "Profiles: $profile_count"
    
    # Save database info to file
    cat > "${BACKUP_DIR}/${BACKUP_PREFIX}_info.json" <<EOF
{
    "backup_timestamp": "$(date -Iseconds)",
    "database_info": {
        "host": "$USERS_DB_HOST",
        "port": "$USERS_DB_PORT",
        "database_name": "$USERS_DB_NAME",
        "size_pretty": "$db_size",
        "table_count": $table_count,
        "user_count": $user_count,
        "profile_count": $profile_count
    },
    "backup_settings": {
        "backup_prefix": "$BACKUP_PREFIX",
        "retention_days": $RETENTION_DAYS,
        "max_backups": $MAX_BACKUPS
    }
}
EOF
    
    log_success "Database information gathered"
}

# Create full database backup
create_full_backup() {
    log_info "Creating full database backup..."
    
    local backup_file="${BACKUP_DIR}/${BACKUP_PREFIX}_full.sql"
    local backup_file_compressed="${backup_file}.gz"
    
    export PGPASSWORD="$USERS_DB_PASSWORD"
    
    # Create full backup with all data, schemas, and permissions
    local backup_success=false
    
    if [[ "$USE_DOCKER_EXEC" == "true" ]]; then
        log_info "Using docker exec fallback for backup..."
        if docker exec -e PGPASSWORD="$USERS_DB_PASSWORD" "$DOCKER_CONTAINER_NAME" \
            pg_dump \
            --username="$USERS_DB_USER" \
            --dbname="$USERS_DB_NAME" \
            --verbose \
            --clean \
            --if-exists \
            --create \
            --format=plain \
            --encoding=UTF8 \
            --no-password \
            > "$backup_file"; then
            backup_success=true
        fi
    else
        if pg_dump \
            --host="$USERS_DB_HOST" \
            --port="$USERS_DB_PORT" \
            --username="$USERS_DB_USER" \
            --dbname="$USERS_DB_NAME" \
            --verbose \
            --clean \
            --if-exists \
            --create \
            --format=plain \
            --encoding=UTF8 \
            --no-password \
            > "$backup_file"; then
            backup_success=true
        fi
    fi
    
    if [[ "$backup_success" == "true" ]]; then
        # Compress the backup
        gzip "$backup_file"
        
        local backup_size=$(du -h "$backup_file_compressed" | cut -f1)
        log_success "Full backup created: $(basename "$backup_file_compressed") ($backup_size)"
        
        return 0
    else
        log_error "Full backup failed"
        return 1
    fi
}

# Create schema-only backup
create_schema_backup() {
    log_info "Creating schema-only backup..."
    
    local schema_file="${BACKUP_DIR}/${BACKUP_PREFIX}_schema.sql"
    
    export PGPASSWORD="$USERS_DB_PASSWORD"
    
    # Create schema-only backup
    local backup_success=false
    
    if [[ "$USE_DOCKER_EXEC" == "true" ]]; then
        if docker exec -e PGPASSWORD="$USERS_DB_PASSWORD" "$DOCKER_CONTAINER_NAME" \
            pg_dump \
            --username="$USERS_DB_USER" \
            --dbname="$USERS_DB_NAME" \
            --schema-only \
            --clean \
            --if-exists \
            --create \
            --format=plain \
            --encoding=UTF8 \
            --no-password \
            > "$schema_file"; then
            backup_success=true
        fi
    else
        if pg_dump \
            --host="$USERS_DB_HOST" \
            --port="$USERS_DB_PORT" \
            --username="$USERS_DB_USER" \
            --dbname="$USERS_DB_NAME" \
            --schema-only \
            --clean \
            --if-exists \
            --create \
            --format=plain \
            --encoding=UTF8 \
            --no-password \
            > "$schema_file"; then
            backup_success=true
        fi
    fi
    
    if [[ "$backup_success" == "true" ]]; then
        local schema_size=$(du -h "$schema_file" | cut -f1)
        log_success "Schema backup created: $(basename "$schema_file") ($schema_size)"
        
        return 0
    else
        log_error "Schema backup failed"
        return 1
    fi
}

# Create custom format backup (for faster restore)
create_custom_backup() {
    log_info "Creating custom format backup..."
    
    local custom_file="${BACKUP_DIR}/${BACKUP_PREFIX}_custom.backup"
    
    export PGPASSWORD="$USERS_DB_PASSWORD"
    
    # Create custom format backup (smaller, faster restore)
    local backup_success=false
    
    if [[ "$USE_DOCKER_EXEC" == "true" ]]; then
        # For docker exec, we need to output to stdout then redirect
        if docker exec -e PGPASSWORD="$USERS_DB_PASSWORD" "$DOCKER_CONTAINER_NAME" \
            pg_dump \
            --username="$USERS_DB_USER" \
            --dbname="$USERS_DB_NAME" \
            --verbose \
            --clean \
            --if-exists \
            --create \
            --format=custom \
            --compress=9 \
            --encoding=UTF8 \
            --no-password \
            > "$custom_file"; then
            backup_success=true
        fi
    else
        if pg_dump \
            --host="$USERS_DB_HOST" \
            --port="$USERS_DB_PORT" \
            --username="$USERS_DB_USER" \
            --dbname="$USERS_DB_NAME" \
            --verbose \
            --clean \
            --if-exists \
            --create \
            --format=custom \
            --compress=9 \
            --encoding=UTF8 \
            --no-password \
            --file="$custom_file"; then
            backup_success=true
        fi
    fi
    
    if [[ "$backup_success" == "true" ]]; then
        local custom_size=$(du -h "$custom_file" | cut -f1)
        log_success "Custom backup created: $(basename "$custom_file") ($custom_size)"
        
        return 0
    else
        log_error "Custom backup failed"
        return 1
    fi
}

# Verify backup integrity
verify_backups() {
    log_info "Verifying backup integrity..."
    
    local verification_failed=false
    
    # Check compressed full backup
    local full_backup="${BACKUP_DIR}/${BACKUP_PREFIX}_full.sql.gz"
    if [[ -f "$full_backup" ]]; then
        if gzip -t "$full_backup" >/dev/null 2>&1; then
            log_success "Full backup integrity: OK"
        else
            log_error "Full backup integrity: FAILED"
            verification_failed=true
        fi
    fi
    
    # Check custom backup
    local custom_backup="${BACKUP_DIR}/${BACKUP_PREFIX}_custom.backup"
    if [[ -f "$custom_backup" ]]; then
        # For custom format, we can list the contents to verify
        if pg_restore --list "$custom_backup" >/dev/null 2>&1; then
            log_success "Custom backup integrity: OK"
        else
            log_error "Custom backup integrity: FAILED"
            verification_failed=true
        fi
    fi
    
    # Check schema backup
    local schema_backup="${BACKUP_DIR}/${BACKUP_PREFIX}_schema.sql"
    if [[ -f "$schema_backup" ]]; then
        if [[ -s "$schema_backup" ]]; then
            log_success "Schema backup integrity: OK"
        else
            log_error "Schema backup integrity: FAILED (empty file)"
            verification_failed=true
        fi
    fi
    
    if [[ "$verification_failed" == "true" ]]; then
        log_error "Backup verification failed"
        return 1
    else
        log_success "All backups verified successfully"
        return 0
    fi
}

# Calculate and save checksums
calculate_checksums() {
    log_info "Calculating backup checksums..."
    
    local checksum_file="${BACKUP_DIR}/${BACKUP_PREFIX}_checksums.sha256"
    
    cd "$BACKUP_DIR"
    
    # Calculate checksums for all backup files
    find . -name "${BACKUP_PREFIX}_*" -type f -exec sha256sum {} + > "$checksum_file"
    
    log_success "Checksums saved to: $(basename "$checksum_file")"
}

# Clean old backups
cleanup_old_backups() {
    log_info "Cleaning up old backups (retention: $RETENTION_DAYS days, max: $MAX_BACKUPS backups)..."
    
    # Remove backups older than retention period
    find "$BACKUP_DIR" -name "users_db_backup_*" -type f -mtime +$RETENTION_DAYS -delete 2>/dev/null || true
    
    # Keep only the most recent backups
    local backup_sets=$(ls -1 "$BACKUP_DIR"/users_db_backup_*_info.json 2>/dev/null | sed 's/_info.json$//' | sort -r)
    local count=0
    
    while IFS= read -r backup_prefix; do
        ((count++))
        if [[ $count -gt $MAX_BACKUPS ]]; then
            log_info "Removing old backup set: $(basename "$backup_prefix")"
            rm -f "${backup_prefix}"_* 2>/dev/null || true
        fi
    done <<< "$backup_sets"
    
    log_success "Old backups cleaned up"
}

# Create backup instructions
create_instructions() {
    log_info "Creating backup instructions..."
    
    local instructions_file="${BACKUP_DIR}/${BACKUP_PREFIX}_INSTRUCTIONS.md"
    
    cat > "$instructions_file" <<EOF
# Users Database Backup Instructions

**Backup Created:** $(date)
**Backup Prefix:** $BACKUP_PREFIX

## Backup Files

- \`${BACKUP_PREFIX}_full.sql.gz\` - Complete database backup (compressed)
- \`${BACKUP_PREFIX}_custom.backup\` - Custom format backup (fastest restore)
- \`${BACKUP_PREFIX}_schema.sql\` - Schema-only backup
- \`${BACKUP_PREFIX}_info.json\` - Database metadata and backup info
- \`${BACKUP_PREFIX}_checksums.sha256\` - File integrity checksums

## Restoration Commands

### Full Restore (creates new database):
\`\`\`bash
# Decompress and restore
gunzip -c ${BACKUP_PREFIX}_full.sql.gz | psql -h HOST -p PORT -U USER postgres
\`\`\`

### Custom Format Restore (fastest):
\`\`\`bash
# Create database first
createdb -h HOST -p PORT -U USER $USERS_DB_NAME

# Restore data
pg_restore -h HOST -p PORT -U USER -d $USERS_DB_NAME \\
  --clean --if-exists --create --verbose \\
  ${BACKUP_PREFIX}_custom.backup
\`\`\`

### Schema-Only Restore:
\`\`\`bash
psql -h HOST -p PORT -U USER -d postgres -f ${BACKUP_PREFIX}_schema.sql
\`\`\`

## Verification

1. Check backup integrity:
   \`\`\`bash
   sha256sum -c ${BACKUP_PREFIX}_checksums.sha256
   \`\`\`

2. Test connection to restored database:
   \`\`\`bash
   pg_isready -h HOST -p PORT -U USER -d $USERS_DB_NAME
   \`\`\`

## Rollback to Docker Environment

If you need to restore the db_users Docker service:

1. Restore the docker-compose.yml service definition from backup
2. Restore the users database data:
   \`\`\`bash
   docker-compose up -d db_users
   docker exec -i \$(docker-compose ps -q db_users) \\
     psql -U postgres -d postgres < ${BACKUP_PREFIX}_full.sql
   \`\`\`

## Important Notes

- These backups contain all user data including encrypted PII
- Store backups securely and follow data protection regulations
- Test restore procedures before relying on backups
- Backup retention: $RETENTION_DAYS days, maximum $MAX_BACKUPS backup sets

EOF
    
    log_success "Instructions created: $(basename "$instructions_file")"
}

# Generate backup summary
generate_summary() {
    log_info "Generating backup summary..."
    
    local summary_file="${BACKUP_DIR}/${BACKUP_PREFIX}_SUMMARY.txt"
    
    # Calculate total backup size
    local total_size=$(du -sh "$BACKUP_DIR" | cut -f1)
    local backup_files=$(ls -la "$BACKUP_DIR"/${BACKUP_PREFIX}_* 2>/dev/null | wc -l)
    
    cat > "$summary_file" <<EOF
Users Database Backup Summary
============================

Backup Date: $(date)
Backup Prefix: $BACKUP_PREFIX
Database: $USERS_DB_NAME at $USERS_DB_HOST:$USERS_DB_PORT

Files Created: $backup_files
Total Size: $total_size
Backup Directory: $BACKUP_DIR

Status: COMPLETED SUCCESSFULLY

File List:
$(ls -lh "$BACKUP_DIR"/${BACKUP_PREFIX}_* 2>/dev/null || echo "No backup files found")

Next Steps:
1. Verify backups using checksums
2. Test restore procedure in development
3. Proceed with users database removal
4. Keep backups for rollback capability

EOF
    
    log_success "Summary created: $(basename "$summary_file")"
    
    # Display summary
    echo
    echo "=================================="
    echo "    BACKUP COMPLETED SUCCESSFULLY"
    echo "=================================="
    echo
    cat "$summary_file"
    echo
}

# Main execution
main() {
    echo "Users Database Backup Script"
    echo "============================"
    echo
    
    check_prerequisites
    create_backup_directory
    test_database_connection
    get_database_info
    
    echo
    log_info "Starting backup process..."
    
    # Create all backup types
    create_full_backup || exit 1
    create_schema_backup || exit 1
    create_custom_backup || exit 1
    
    # Verify and finalize
    verify_backups || exit 1
    calculate_checksums
    cleanup_old_backups
    create_instructions
    generate_summary
    
    echo "🎉 Backup process completed successfully!"
    echo "📁 Backups saved to: $BACKUP_DIR"
    echo "📝 See ${BACKUP_PREFIX}_INSTRUCTIONS.md for restore procedures"
    echo
}

# Run main function if script is executed directly
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi