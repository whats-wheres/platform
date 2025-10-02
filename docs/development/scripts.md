# Scripts Directory

This directory contains scripts for database migration, backup, and quality assurance related to the user database consolidation project.

## User Database Migration Scripts

### `export_users_for_supabase.py`

Comprehensive user data export script for migration to Supabase.

**Features:**
- **Database Flexibility**: Supports both consolidated (default) and legacy users database
- **Transaction Safety**: Uses `atomic_transaction()` helper with database alias validation
- **Memory Efficient**: Iterator-based processing for large datasets
- **Comprehensive Export**: All user-related models with metadata and integrity checks

**Basic Usage:**
```bash
# Export from consolidated database (standard)
python export_users_for_supabase.py --output-dir ./exports

# Export from legacy users database (rollback scenarios)
python export_users_for_supabase.py \
  --users-db-host localhost \
  --users-db-port 5433 \
  --output-dir ./legacy_exports
```

**Advanced Options:**
```bash
# Date-filtered export with custom batch size
python export_users_for_supabase.py \
  --output-dir ./exports \
  --batch-size 50 \
  --since 2024-01-01 \
  --until 2024-12-31 \
  --skip-proximity-dedup
```

**Recent Enhancements:**
- Added `atomic_transaction()` method with database alias validation
- Enhanced legacy database connection handling with clear warnings
- Improved error messaging and connection validation
- Updated documentation to clarify legacy database usage scenarios

### `backup_users_db.sh`

Creates comprehensive backups of the users database with multiple formats and verification.

**Features:**
- **Docker Compose Compatibility**: Automatically detects V1/V2 and uses appropriate command
- **Multiple Backup Formats**: Custom format for fast restore, SQL dump for compatibility
- **Connection Resilience**: Falls back to `docker exec` if network connection fails
- **Comprehensive Metadata**: JSON info files with backup statistics and verification data

**Usage:**
```bash
# Standard backup
./backup_users_db.sh

# Custom backup location
./backup_users_db.sh /path/to/backup/directory
```

**Output Files:**
- `users_db_backup_TIMESTAMP_custom.backup` - PostgreSQL custom format
- `users_db_backup_TIMESTAMP_full.sql.gz` - Compressed SQL dump  
- `users_db_backup_TIMESTAMP_info.json` - Backup metadata and statistics

**Recent Enhancements:**
- Added Docker Compose V2 compatibility with automatic detection
- Enhanced connection fallback mechanisms
- Improved error handling and user feedback
- Added `detect_compose_command()` function for version compatibility

### `rollback_users_db.sh`

Emergency rollback script to restore users database service and data.

**Features:**
- **Automated Compose Merging**: Intelligent Docker Compose file merging using `yq` tool
- **Manual Merge Assistance**: Comprehensive guidance when automation fails
- **Docker Compose Compatibility**: Supports both V1 and V2 with automatic detection
- **Graceful Django Checks**: Enhanced database connectivity tests with proper error handling
- **Interactive and Automatic Modes**: Supports both user-guided and automated rollback scenarios

**Usage:**
```bash
# Interactive rollback (recommended)
./rollback_users_db.sh

# Automatic rollback with latest backup
./rollback_users_db.sh --auto

# Rollback specific backup
./rollback_users_db.sh users_db_backup_20250901_143022

# Database-only rollback (skip code changes)
./rollback_users_db.sh --backup-only
```

**Recent Enhancements:**
- Added `attempt_automated_compose_merge()` function using `yq` tool
- Enhanced `provide_manual_merge_assistance()` with intelligent guidance
- Improved Django database checks to skip gracefully when services unavailable
- Added Docker Compose V2 compatibility throughout the script
- Enhanced error handling and user feedback

## Code Quality Assurance

### `check_users_db_references.sh`

CI enforcement script to prevent reintroduction of hardcoded users database references.

**Features:**
- **Comprehensive Pattern Detection**: Detects `.using('users')`, `DATABASES['users']`, and other forbidden patterns
- **Smart Exclusions**: Automatically excludes migration files, backup scripts, and documentation
- **Flexible Scanning**: Supports both manual execution and CI integration
- **Detailed Reporting**: Shows exact file locations and line numbers of violations

**Usage:**
```bash
# Manual check of current directory
./check_users_db_references.sh

# CI integration with custom path
./check_users_db_references.sh /path/to/codebase
```

**Detected Patterns:**
- `\.using\(['"]users['"])`  - Django ORM .using('users') calls  
- `DATABASES\[['"]users['"]` - Direct DATABASES['users'] dictionary access
- `DatabaseRouter.*users` - Database router references to users database
- `db_alias.*=.*['"]users['"]` - Hardcoded db_alias='users' assignments

**Exit Codes:**
- `0`: All checks passed, no violations found
- `1`: Violations detected, review required

## Docker Compose Compatibility

All scripts now support both Docker Compose V1 (`docker-compose`) and V2 (`docker compose`) through the `detect_compose_command()` function:

```bash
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
        fi
    fi
}
```

This ensures scripts work across different Docker installations and deployment environments.

## Quality Standards

All scripts follow consistent quality standards:

- **Error Handling**: Comprehensive error detection and graceful degradation
- **Logging**: Detailed logging with timestamps and severity levels
- **User Feedback**: Clear progress indicators and informative messages
- **British English**: Consistent use of British spelling and terminology
- **Documentation**: Inline comments and comprehensive help text
- **Validation**: Input validation and dependency checking
- **Compatibility**: Cross-platform and version compatibility considerations

## Integration with CI/CD

The `check_users_db_references.sh` script is designed for CI/CD integration:

```yaml
# Example GitHub Actions step
- name: Check for forbidden users DB references
  run: |
    chmod +x scripts/check_users_db_references.sh
    ./scripts/check_users_db_references.sh .
```

This ensures code quality standards are maintained and prevents regression of database consolidation work.