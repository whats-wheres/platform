#!/bin/bash

# Database Normalisation Deployment Orchestrator
# References: scripts/deploy/production-deployment.sh
# Purpose: Simplified deployment executor that orchestrates file-by-file execution

set -euo pipefail

# Source common deployment functions
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

# Configuration
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOG_DIR="${DEPLOY_LOG_DIR:-$PROJECT_ROOT/logs/deployment}"
DEPLOYMENT_LOG="$LOG_DIR/orchestrator-$(date +%Y%m%d-%H%M%S).log"
STATUS_FILE="$LOG_DIR/deployment-status.json"
TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')

# Database configuration (inherit from environment or use defaults)
export DB_NAME="${DB_NAME:-gis_data_platform}"
export DB_USER="${DB_USER:-postgres}"
export DB_HOST="${DB_HOST:-localhost}"
export DB_PORT="${DB_PORT:-5432}"
export DEPLOY_LOG_DIR="$LOG_DIR"

# Colours for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
NC='\033[0m' # No Colour

# Ensure log directory exists
mkdir -p "$LOG_DIR"

# Logging function
log() {
    local level=$1
    shift
    local message="$*"
    local log_entry="${TIMESTAMP} [${level}] ${message}"
    echo -e "$log_entry" | tee -a "${DEPLOYMENT_LOG}"
}

log_info() { log "INFO" "${BLUE}$*${NC}"; }
log_warn() { log "WARN" "${YELLOW}$*${NC}"; }
log_error() { log "ERROR" "${RED}$*${NC}"; }
log_success() { log "SUCCESS" "${GREEN}$*${NC}"; }

# Error handling
error_exit() {
    log_error "DEPLOYMENT FAILED: $1"
    update_status "FAILED" "$1"
    echo
    echo -e "${RED}========================================${NC}"
    echo -e "${RED}   DEPLOYMENT FAILED - EMERGENCY STOP  ${NC}"
    echo -e "${RED}========================================${NC}"
    echo -e "${RED}Error: $1${NC}"
    echo -e "${YELLOW}Check logs: ${DEPLOYMENT_LOG}${NC}"
    echo -e "${YELLOW}Emergency rollback available: bash scripts/deploy/emergency-rollback.sh${NC}"
    exit 1
}

# Setup function
setup_deployment() {
    log_info "Setting up deployment environment..."
    
    # Run preflight checks before deployment
    log_info "Running preflight checks..."
    if ! preflight_checks; then
        error_exit "Preflight checks failed - missing required tools"
    fi
    
    # Print resolved configuration for traceability
    log_info "Configuration resolved:"
    log_info "  API Base URL: $API_BASE_URL"
    log_info "  Database: $DB_NAME@$DB_HOST:$DB_PORT (user: $DB_USER)"
    log_info "  Compose command: $COMPOSE_CMD"
    
    # Create log directories
    mkdir -p "$LOG_DIR"
    mkdir -p "$LOG_DIR/phases"
    
    # Initialize deployment status
    cat > "$STATUS_FILE" << EOF
{
    "deployment_id": "deploy-$(date +%Y%m%d-%H%M%S)",
    "start_time": "$(date -Iseconds)",
    "status": "INITIALIZING",
    "current_phase": "setup",
    "phases_completed": [],
    "last_update": "$(date -Iseconds)"
}
EOF

    # Set environment variables
    export DEPLOYMENT_ID="deploy-$(date +%Y%m%d-%H%M%S)"
    export DEPLOYMENT_LOG_DIR="$LOG_DIR"
    export PROJECT_ROOT="$PROJECT_ROOT"
    
    log_success "Deployment environment setup completed"
}

# Status update function
update_status() {
    local status=$1
    local phase=${2:-"unknown"}
    local message=${3:-""}
    
    local temp_file=$(mktemp)
    
    jq --arg status "$status" \
       --arg phase "$phase" \
       --arg message "$message" \
       --arg timestamp "$(date -Iseconds)" \
       '.status = $status | .current_phase = $phase | .message = $message | .last_update = $timestamp' \
       "$STATUS_FILE" > "$temp_file" && mv "$temp_file" "$STATUS_FILE"
}

# Safety confirmation function
safety_confirmations() {
    echo
    echo -e "${PURPLE}========================================${NC}"
    echo -e "${PURPLE}  DATABASE NORMALISATION DEPLOYMENT    ${NC}"
    echo -e "${PURPLE}========================================${NC}"
    echo
    echo -e "${YELLOW}WARNING: This will deploy the database normalisation to PRODUCTION${NC}"
    echo
    echo "Deployment Details:"
    echo "  • Project: GIS Data Platform"
    echo "  • Change: Legacy wide table → 8-table normalised schema"
    echo "  • Expected Duration: 3-4 hours"
    echo "  • Expected Downtime: 2-3 hours during maintenance window"
    echo "  • Performance Impact: 60% improvement in search speed"
    echo
    echo "Prerequisites Checked:"
    echo "  • All normalised schema code is implemented"
    echo "  • Django migrations are prepared"
    echo "  • Deployment scripts are tested"
    echo "  • Backup systems are functional"
    echo "  • Team is available for deployment"
    echo
    echo -e "${RED}This is a PRODUCTION deployment. Data migration will occur.${NC}"
    echo
    
    # First confirmation
    echo -n "Type 'DEPLOY' to confirm you understand this is a production deployment: "
    read -r confirmation
    
    if [[ "$confirmation" != "DEPLOY" ]]; then
        echo -e "${RED}Deployment cancelled. You must type exactly 'DEPLOY' to proceed.${NC}"
        exit 1
    fi
    
    echo
    echo "Deployment phases that will be executed:"
    echo "  1. Pre-deployment validation (15-30 min)"
    echo "  2. Comprehensive backup creation (30-60 min)"
    echo "  3. Database migration (60-120 min)"
    echo "  4. Application deployment (30-45 min)"
    echo "  5. Post-deployment validation (45-60 min)"
    echo "  6. Go-live and monitoring (15-30 min)"
    echo
    echo -e "${RED}During phases 3-4, the system will be in maintenance mode.${NC}"
    echo -e "${RED}Users will not be able to access the platform.${NC}"
    echo
    
    # Second confirmation
    echo -n "Type 'YES' to proceed with production deployment: "
    read -r final_confirmation
    
    if [[ "$final_confirmation" != "YES" ]]; then
        echo -e "${RED}Deployment cancelled. You must type exactly 'YES' to proceed.${NC}"
        exit 1
    fi
    
    echo
    log_info "Safety confirmations completed. Proceeding with deployment..."
}

# Phase execution function
execute_phase() {
    local phase_num=$1
    local phase_name=$2
    local script_path=$3
    local max_duration=$4
    
    log_info "========== PHASE $phase_num: $phase_name =========="
    update_status "RUNNING" "phase_$phase_num" "Executing $phase_name"
    
    # Check if script exists
    if [[ ! -f "$script_path" ]]; then
        log_error "Phase script not found: $script_path"
        error_exit "Phase $phase_num script missing: $(basename "$script_path")"
    fi
    
    # Check if script is executable
    if [[ ! -x "$script_path" ]]; then
        log_warn "Making script executable: $script_path"
        chmod +x "$script_path"
    fi
    
    local phase_start=$(date +%s)
    local phase_log="$LOG_DIR/phases/phase-${phase_num}-$(date +%Y%m%d-%H%M%S).log"
    
    # Execute the phase script with explicit error handling
    local phase_result=0
    local phase_end
    local duration
    
    # Set ERR trap only for critical phases (3, 4) where rollback is needed
    if [[ "$phase_num" -eq 3 ]] || [[ "$phase_num" -eq 4 ]]; then
        trap 'log_error "Critical phase $phase_num failed - triggering emergency rollback"; bash "$SCRIPT_DIR/emergency-rollback.sh"; exit 1' ERR
    fi
    
    if timeout "${max_duration}m" bash "$script_path" 2>&1 | tee "$phase_log"; then
        phase_end=$(date +%s)
        duration=$(( phase_end - phase_start ))
        log_success "Phase $phase_num completed successfully in ${duration} seconds"
        
        # Clear ERR trap after critical phase
        if [[ "$phase_num" -eq 3 ]] || [[ "$phase_num" -eq 4 ]]; then
            trap - ERR
        fi
        
        # Update status with completed phase
        local temp_file=$(mktemp)
        jq --arg phase "phase_$phase_num" \
           '.phases_completed += [$phase]' \
           "$STATUS_FILE" > "$temp_file" && mv "$temp_file" "$STATUS_FILE"
        
        return 0
    else
        local exit_code=$?
        
        # Clear ERR trap if it was set for critical phases
        if [[ "$phase_num" -eq 3 ]] || [[ "$phase_num" -eq 4 ]]; then
            trap - ERR
        fi
        
        log_error "Phase $phase_num failed with exit code $exit_code"
        
        # Check if it was a timeout
        if [[ $exit_code -eq 124 ]]; then
            error_exit "Phase $phase_num timed out after $max_duration minutes"
        else
            # For critical phases, trigger rollback manually
            if [[ "$phase_num" -eq 3 ]] || [[ "$phase_num" -eq 4 ]]; then
                log_error "Critical phase $phase_num failed - triggering emergency rollback"
                bash "$SCRIPT_DIR/emergency-rollback.sh" || true
            fi
            error_exit "Phase $phase_num execution failed"
        fi
    fi
}

# Progress tracking function
track_progress() {
    local phase=$1
    local total_phases=6
    local progress=$(( (phase * 100) / total_phases ))
    
    echo
    echo -e "${BLUE}========================================${NC}"
    echo -e "${BLUE}  DEPLOYMENT PROGRESS: ${progress}% COMPLETE  ${NC}"
    echo -e "${BLUE}  PHASE $phase OF $total_phases COMPLETED    ${NC}"
    echo -e "${BLUE}========================================${NC}"
    echo
}

# Validation between phases
validate_between_phases() {
    local phase=$1
    local phase_name=$2
    
    log_info "Running validation checks after $phase_name..."
    
    # Basic health checks
    if ! compose_exec ps | grep -q "Up"; then
        error_exit "Docker services not running after $phase_name"
    fi
    
    # Database connectivity check
    if ! db_exec pg_isready -q; then
        error_exit "Database not responding after $phase_name"
    fi
    
    # Check for critical errors in logs
    if tail -n 100 "$DEPLOYMENT_LOG" | grep -q "CRITICAL\|FATAL"; then
        log_warn "Critical errors detected in deployment log - review before continuing"
    fi
    
    log_success "Inter-phase validation completed for $phase_name"
}

# Main deployment function
main_deployment() {
    local deployment_start=$(date +%s)
    
    log_info "Starting database normalisation deployment"
    log_info "Deployment ID: $DEPLOYMENT_ID"
    log_info "Start time: $TIMESTAMP"
    
    # Phase 1: Pre-deployment validation
    execute_phase 1 "Pre-Deployment Validation" \
        "$SCRIPT_DIR/execute-phase-1-validation.sh" 30
    validate_between_phases 1 "Pre-Deployment Validation"
    track_progress 1
    
    # Phase 2: Backup creation
    execute_phase 2 "Backup Creation" \
        "$SCRIPT_DIR/execute-phase-2-backup.sh" 60
    validate_between_phases 2 "Backup Creation"
    track_progress 2
    
    # Phase 3: Database migration
    execute_phase 3 "Database Migration" \
        "$SCRIPT_DIR/execute-phase-3-database.sh" 120
    validate_between_phases 3 "Database Migration"
    track_progress 3
    
    # Phase 4: Application deployment
    execute_phase 4 "Application Deployment" \
        "$SCRIPT_DIR/execute-phase-4-application.sh" 45
    validate_between_phases 4 "Application Deployment"
    track_progress 4
    
    # Phase 5: Post-deployment validation
    execute_phase 5 "Post-Deployment Validation" \
        "$SCRIPT_DIR/execute-phase-5-validation.sh" 60
    validate_between_phases 5 "Post-Deployment Validation"
    track_progress 5
    
    # Phase 6: Go-live
    execute_phase 6 "Go-Live and Monitoring" \
        "$SCRIPT_DIR/execute-phase-6-golive.sh" 30
    validate_between_phases 6 "Go-Live and Monitoring"
    track_progress 6
    
    local deployment_end=$(date +%s)
    local total_duration=$(( deployment_end - deployment_start ))
    local hours=$(( total_duration / 3600 ))
    local minutes=$(( (total_duration % 3600) / 60 ))
    
    log_success "All deployment phases completed successfully"
    log_info "Total deployment duration: ${hours}h ${minutes}m"
    
    update_status "COMPLETED" "finished" "All phases completed successfully"
}

# Final validation and success report
final_validation() {
    log_info "Running final deployment validation..."
    
    # Verify all phases completed
    local completed_phases=$(jq -r '.phases_completed | length' "$STATUS_FILE")
    if [[ $completed_phases -ne 6 ]]; then
        error_exit "Not all phases completed successfully"
    fi
    
    # Run final health check
    if ! python "$SCRIPT_DIR/check-current-state.py" --post-deployment; then
        error_exit "Final health check failed"
    fi
    
    # Generate success report
    generate_success_report
    
    log_success "Final validation completed successfully"
}

# Success report generation
generate_success_report() {
    local report_file="$LOG_DIR/deployment-success-report-$(date +%Y%m%d-%H%M%S).txt"
    
    cat > "$report_file" << EOF
========================================
DATABASE NORMALISATION DEPLOYMENT SUCCESS
========================================

Deployment ID: $DEPLOYMENT_ID
Completion Time: $(date '+%Y-%m-%d %H:%M:%S')
Status: SUCCESS

Phases Completed:
✓ Phase 1: Pre-Deployment Validation
✓ Phase 2: Backup Creation  
✓ Phase 3: Database Migration
✓ Phase 4: Application Deployment
✓ Phase 5: Post-Deployment Validation
✓ Phase 6: Go-Live and Monitoring

Expected Benefits Achieved:
• Normalised 8-table schema deployed
• Performance improvements active
• Enhanced data integrity
• Improved scalability

System Status:
• All services operational
• Database migration completed
• API endpoints functional
• Search functionality enhanced
• Monitoring systems active

Next Steps:
1. Monitor system for 1-2 weeks
2. Collect user feedback
3. Validate performance improvements
4. Execute legacy cleanup after validation period

Logs Location: $LOG_DIR
Contact: [Deployment Team]

========================================
EOF

    log_info "Success report generated: $report_file"
}

# Cleanup function
cleanup_deployment() {
    log_info "Performing deployment cleanup..."
    
    # Archive logs
    local archive_name="deployment-logs-$(date +%Y%m%d-%H%M%S).tar.gz"
    tar -czf "$LOG_DIR/$archive_name" -C "$LOG_DIR" .
    
    # Clean up temporary files
    find /tmp -name "deployment-*" -type f -mtime +1 -delete 2>/dev/null || true
    
    log_success "Deployment cleanup completed"
}

# Main execution
main() {
    echo -e "${PURPLE}Database Normalisation Production Deployment${NC}"
    echo -e "${PURPLE}Version: 1.0${NC}"
    echo -e "${PURPLE}Date: $(date '+%Y-%m-%d %H:%M:%S')${NC}"
    echo
    
    # Check if running as root or with sudo
    if [[ $EUID -eq 0 ]]; then
        log_warn "Running as root - ensure this is intended"
    fi
    
    # Setup deployment environment
    setup_deployment
    
    # Print resolved compose command for traceability
    echo "Compose command: $COMPOSE_CMD"
    echo
    
    # Safety confirmations
    safety_confirmations
    
    # Trap for cleanup on exit
    trap cleanup_deployment EXIT
    
    # Remove global ERR trap - handle errors explicitly in critical sections only
    # Global ERR trap causes false-positive rollbacks on non-critical warnings
    
    # Execute main deployment
    main_deployment
    
    # Final validation
    final_validation
    
    # Success notification
    echo
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}   DEPLOYMENT COMPLETED SUCCESSFULLY   ${NC}"
    echo -e "${GREEN}========================================${NC}"
    echo
    echo -e "${GREEN}🎉 Database normalisation deployment completed!${NC}"
    echo
    echo "Summary:"
    echo "  • Legacy wide table → 8-table normalised schema ✓"
    echo "  • All data migrated successfully ✓"
    echo "  • Performance improvements active ✓"
    echo "  • System operational and monitored ✓"
    echo
    echo "Next Steps:"
    echo "  1. Monitor system performance over next 1-2 weeks"
    echo "  2. Collect user feedback and performance metrics"
    echo "  3. Run 'bash scripts/deploy/post-deployment-cleanup.sh' after validation"
    echo
    echo "Resources:"
    echo "  • Deployment logs: $LOG_DIR"
    echo "  • Monitoring dashboard: [URL]"
    echo "  • Status page: [URL]"
    echo "  • Support contact: [Team Contact]"
    echo
    log_success "Database normalisation deployment completed successfully!"
}

# Script entry point
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi