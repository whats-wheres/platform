#!/bin/bash
# Nominatim Data Management Script
# Handles initial setup, data import, and maintenance for self-hosted Nominatim

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENV_FILE="${PROJECT_ROOT}/gis_data_platform/.env"

# Load environment variables
if [ -f "$ENV_FILE" ]; then
    source "$ENV_FILE"
else
    echo "Warning: Environment file not found at $ENV_FILE"
fi

# Default configuration
NOMINATIM_CONTAINER="${NOMINATIM_CONTAINER:-gis_data_platform-nominatim}"
BACKUP_DIR="${NOMINATIM_BACKUP_DIR:-./backups/nominatim}"

# Colours for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to check container status
check_container() {
    if ! docker ps -q -f name="$NOMINATIM_CONTAINER" | grep -q .; then
        log_error "Nominatim container '$NOMINATIM_CONTAINER' is not running"
        return 1
    fi
    return 0
}

# Function to check available disk space
check_disk_space() {
    local required_gb=$1
    local available_gb=$(df -BG . | tail -1 | awk '{print $4}' | sed 's/G//')

    if [ "$available_gb" -lt "$required_gb" ]; then
        log_error "Insufficient disk space. Required: ${required_gb}GB, Available: ${available_gb}GB"
        return 1
    fi

    log_info "Disk space check passed: ${available_gb}GB available (${required_gb}GB required)"
    return 0
}

# Function to monitor import progress
monitor_import() {
    log_info "Monitoring Nominatim import progress..."
    log_info "This may take 6-12 hours for global data import"
    log_info "Monitor with: docker logs -f $NOMINATIM_CONTAINER"

    # Wait for import to complete
    while true; do
        if docker logs --tail 50 "$NOMINATIM_CONTAINER" 2>/dev/null | grep -q "nominatim.*import.*finished"; then
            log_info "Import completed successfully!"
            break
        elif docker logs --tail 50 "$NOMINATIM_CONTAINER" 2>/dev/null | grep -q "ERROR\|FATAL"; then
            log_error "Import failed - check container logs"
            docker logs --tail 100 "$NOMINATIM_CONTAINER"
            return 1
        fi

        echo -n "."
        sleep 60
    done
}

# Function to perform health check
health_check() {
    log_info "Performing Nominatim health check..."

    if ! check_container; then
        return 1
    fi

    # Test API endpoint
    local test_url="http://localhost:${NOMINATIM_PORT:-8080}/search?q=london&format=json&limit=1"
    if curl -f -s "$test_url" > /dev/null 2>&1; then
        log_info "Health check passed - API responding"
        return 0
    else
        log_error "Health check failed - API not responding"
        return 1
    fi
}

# Function to backup database
backup_database() {
    log_info "Creating Nominatim database backup..."

    if ! check_container; then
        return 1
    fi

    mkdir -p "$BACKUP_DIR"
    local backup_file="${BACKUP_DIR}/nominatim_backup_$(date +%Y%m%d_%H%M%S).sql"

    docker exec "$NOMINATIM_CONTAINER" pg_dump -U nominatim nominatim > "$backup_file"

    if [ $? -eq 0 ]; then
        log_info "Backup created: $backup_file"

        # Compress backup
        gzip "$backup_file"
        log_info "Backup compressed: ${backup_file}.gz"
    else
        log_error "Backup failed"
        return 1
    fi
}

# Function to restore database
restore_database() {
    local backup_file=$1

    if [ -z "$backup_file" ]; then
        log_error "Backup file path required"
        return 1
    fi

    if [ ! -f "$backup_file" ]; then
        log_error "Backup file not found: $backup_file"
        return 1
    fi

    log_warn "This will replace all existing Nominatim data!"
    read -p "Continue? (y/N): " -n 1 -r
    echo

    if [[ $REPLY =~ ^[Yy]$ ]]; then
        log_info "Restoring database from: $backup_file"

        # Handle compressed files
        if [[ "$backup_file" =~ \.gz$ ]]; then
            gunzip -c "$backup_file" | docker exec -i "$NOMINATIM_CONTAINER" psql -U nominatim -d nominatim
        else
            docker exec -i "$NOMINATIM_CONTAINER" psql -U nominatim -d nominatim < "$backup_file"
        fi

        if [ $? -eq 0 ]; then
            log_info "Database restored successfully"
        else
            log_error "Database restoration failed"
            return 1
        fi
    else
        log_info "Restoration cancelled"
    fi
}

# Function to update data
update_data() {
    log_info "Updating Nominatim data..."

    if ! check_container; then
        return 1
    fi

    docker exec "$NOMINATIM_CONTAINER" nominatim replication --once

    if [ $? -eq 0 ]; then
        log_info "Data update completed"
    else
        log_error "Data update failed"
        return 1
    fi
}

# Function to setup regional import (alternative to global)
setup_regional_import() {
    local region=$1

    if [ -z "$region" ]; then
        log_info "Available regions:"
        log_info "  europe/united-kingdom-latest.osm.pbf (1.2GB)"
        log_info "  europe/germany-latest.osm.pbf (3.5GB)"
        log_info "  north-america/us-latest.osm.pbf (10GB)"
        log_info "  planet-latest.osm.pbf (50GB+)"
        log_info ""
        log_info "Usage: $0 setup-regional <region>"
        log_info "Example: $0 setup-regional europe/united-kingdom-latest.osm.pbf"
        return 1
    fi

    local pbf_url="https://download.geofabrik.de/${region}"

    log_info "Setting up regional import for: $region"
    log_info "PBF URL: $pbf_url"

    # Update environment file
    if [ -f "$ENV_FILE" ]; then
        sed -i "s|NOMINATIM_PBF_URL=.*|NOMINATIM_PBF_URL=$pbf_url|g" "$ENV_FILE"
        log_info "Updated environment file with regional PBF URL"
    fi
}

# Function to show storage usage
show_storage() {
    log_info "Nominatim storage usage:"

    if check_container; then
        docker exec "$NOMINATIM_CONTAINER" du -sh /var/lib/postgresql/16/main 2>/dev/null && echo " (Database)"
        docker exec "$NOMINATIM_CONTAINER" du -sh /nominatim/flatnode 2>/dev/null && echo " (Flatnode)" || true
    fi

    # Show Docker volume sizes
    docker system df -v | grep -E "(nominatim|VOLUME)" || log_warn "Could not retrieve Docker volume information"
}

# Main script logic
case "$1" in
    "check-space")
        check_disk_space ${2:-200}
        ;;
    "monitor-import")
        monitor_import
        ;;
    "health-check")
        health_check
        ;;
    "backup")
        backup_database
        ;;
    "restore")
        restore_database "$2"
        ;;
    "update")
        update_data
        ;;
    "setup-regional")
        setup_regional_import "$2"
        ;;
    "storage")
        show_storage
        ;;
    "full-setup")
        log_info "Starting full Nominatim setup process..."
        check_disk_space 200
        cd "$PROJECT_ROOT/gis_data_platform"
        docker-compose up -d nominatim
        monitor_import
        health_check
        log_info "Setup completed successfully!"
        ;;
    *)
        echo "Nominatim Data Management Script"
        echo ""
        echo "Usage: $0 <command> [options]"
        echo ""
        echo "Commands:"
        echo "  check-space [gb]      Check available disk space (default: 200GB)"
        echo "  monitor-import        Monitor import progress"
        echo "  health-check          Test Nominatim API health"
        echo "  backup                Create database backup"
        echo "  restore <file>        Restore from backup file"
        echo "  update                Update data via replication"
        echo "  setup-regional <pbf>  Setup regional data import"
        echo "  storage               Show storage usage"
        echo "  full-setup            Complete setup process"
        echo ""
        echo "Examples:"
        echo "  $0 full-setup"
        echo "  $0 setup-regional europe/united-kingdom-latest.osm.pbf"
        echo "  $0 backup"
        echo "  $0 health-check"
        ;;
esac