#!/bin/bash

# Phase 4: Application Deployment Execution Script
# References: gis_data_platform/api/datasets/management/commands/deploy_normalized_schema.py
#           scripts/deploy/configuration-management.py
# Purpose: Deploy application updates with Django migrations and service restart

set -euo pipefail

# Source common deployment functions and configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

# Configuration
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
DEPLOY_LOG_DIR="${DEPLOY_LOG_DIR:-$PROJECT_ROOT/logs/deployment}"
PHASE_LOG="$DEPLOY_LOG_DIR/phase-4-application-$(date +%Y%m%d-%H%M%S).log"
APPLICATION_RESULTS="$DEPLOY_LOG_DIR/phase-4-results.json"

# Run preflight checks
preflight_checks || exit 1

# Logging setup
mkdir -p "$(dirname "$PHASE_LOG")"
exec > >(tee -a "$PHASE_LOG")
exec 2>&1

echo "================================================="
echo "PHASE 4: APPLICATION DEPLOYMENT"
echo "================================================="
echo "Start Time: $(date '+%Y-%m-%d %H:%M:%S')"
echo "Script: $0"
echo "Project Root: $PROJECT_ROOT"
echo "Database: $DB_NAME"
echo "Log File: $PHASE_LOG"
echo "================================================="
echo

# Application tracking
app_operations=0
app_successes=0
app_failures=0

log_app_result() {
    local operation=$1
    local status=$2
    local message=$3
    local details=${4:-""}
    local duration=${5:-0}
    
    # Use common.sh helper to build JSON object safely
    local result_entry=$(build_json_object "$operation" "$status" "$message" "$details" "$duration")
    
    # Initialize results file if it doesn't exist
    if [[ ! -f "$APPLICATION_RESULTS" ]]; then
        create_phase_result "4" "operations" "$APPLICATION_RESULTS"
    fi
    
    # Add result to JSON file using common helper
    append_json_array "$APPLICATION_RESULTS" "operations" "$result_entry"
    
    # Log to console with common logging function
    if [[ "$status" == "SUCCESS" ]]; then
        log_common "SUCCESS" "$operation - $message"
        ((app_successes++))
    elif [[ "$status" == "FAIL" ]]; then
        log_common "ERROR" "$operation - $message"
        if [[ -n "$details" ]]; then
            log_common "ERROR" "Details: $details"
        fi
        ((app_failures++))
    else
        log_common "WARN" "$operation - $message"
    fi
    
    ((app_operations++))
}

# Django migration execution
execute_django_migrations() {
    echo -e "${BLUE}Executing Django Migrations...${NC}"
    
    local migration_start=$(date +%s)
    
    cd "$PROJECT_ROOT/gis_data_platform/api"
    
    # Run Django migrations
    if python manage.py migrate 2>&1; then
        local migration_end=$(date +%s)
        local duration=$((migration_end - migration_start))
        
        log_app_result "Django Migrations" "SUCCESS" "Migrations applied successfully in ${duration}s" "" "$duration"
    else
        log_app_result "Django Migrations" "FAIL" "Django migrations failed"
        return 1
    fi
    
    return 0
}

# Register normalized models
register_normalized_models() {
    echo -e "${BLUE}Registering Normalized Models...${NC}"
    
    cd "$PROJECT_ROOT/gis_data_platform/api"
    
    # Test Django ORM with normalized models
    if python manage.py shell -c "
from datasets.models.normalized_schema import *
print('Normalized models imported successfully')
print(f'Available models: {[cls.__name__ for cls in [DatasetCoverage, DatasetMetadata, DatasetEndpoint, Country, Classification]]}')
" 2>&1; then
        log_app_result "Model Registration" "SUCCESS" "Normalized models registered and accessible"
    else
        log_app_result "Model Registration" "FAIL" "Failed to register normalized models"
        return 1
    fi
    
    return 0
}

# Update application configuration
update_application_config() {
    echo -e "${BLUE}Updating Application Configuration...${NC}"
    
    # Run configuration management if available
    if [[ -f "$PROJECT_ROOT/scripts/deploy/configuration-management.py" ]]; then
        if python "$PROJECT_ROOT/scripts/deploy/configuration-management.py" apply --environment production 2>&1; then
            log_app_result "Configuration Update" "SUCCESS" "Production configuration applied"
        else
            log_app_result "Configuration Update" "WARNING" "Configuration update failed"
        fi
    else
        log_app_result "Configuration Update" "WARNING" "Configuration management script not found"
    fi
    
    return 0
}

# Restart services with new configuration
restart_services() {
    echo -e "${BLUE}Restarting Services...${NC}"
    
    cd "$PROJECT_ROOT"
    
    local restart_start=$(date +%s)
    
    # Restart Django/API service
    if compose_exec restart api 2>&1; then
        log_app_result "API Service Restart" "SUCCESS" "API service restarted"
    else
        log_app_result "API Service Restart" "FAIL" "API service restart failed"
        return 1
    fi
    
    # Wait for service to be ready
    echo "Waiting for services to be ready..."
    sleep 30
    
    # Verify services are running
    if compose_exec ps api | grep -q "Up"; then
        local restart_end=$(date +%s)
        local duration=$((restart_end - restart_start))
        
        log_app_result "Service Health Check" "SUCCESS" "Services are running after restart" "" "$duration"
    else
        log_app_result "Service Health Check" "FAIL" "Services not healthy after restart"
        return 1
    fi
    
    return 0
}

# Test API endpoints
test_api_endpoints() {
    echo -e "${BLUE}Testing API Endpoints...${NC}"
    
    local api_base_url="$API_BASE_URL"
    local endpoints=(
        "/health/"
        "/api/datasets/datasets/"
        "/api/datasets/datasets/statistics/"
    )
    
    local failed_endpoints=()
    local passed_endpoints=()
    
    for endpoint in "${endpoints[@]}"; do
        local url="${api_base_url}${endpoint}"
        local response_code
        
        if response_code=$(curl -s -o /dev/null -w "%{http_code}" "$url" --max-time 10 2>/dev/null); then
            if [[ "$response_code" == "200" ]]; then
                passed_endpoints+=("$endpoint")
            else
                failed_endpoints+=("$endpoint ($response_code)")
            fi
        else
            failed_endpoints+=("$endpoint (connection failed)")
        fi
    done
    
    if [[ ${#failed_endpoints[@]} -eq 0 ]]; then
        log_app_result "API Testing" "SUCCESS" "All ${#passed_endpoints[@]} endpoints responding" "${passed_endpoints[*]}"
    else
        log_app_result "API Testing" "FAIL" "Some endpoints failing" "${failed_endpoints[*]}"
        return 1
    fi
    
    return 0
}

# Test search functionality
test_search_functionality() {
    echo -e "${BLUE}Testing Search Functionality...${NC}"
    
    local api_base_url="$API_BASE_URL"
    local search_url="${api_base_url}/api/search/"
    
    # Test basic search
    local response_code
    if response_code=$(curl -s -o /dev/null -w "%{http_code}" "${search_url}?q=test" --max-time 10 2>/dev/null); then
        if [[ "$response_code" == "200" ]]; then
            log_app_result "Search Testing" "SUCCESS" "Search functionality working"
        else
            log_app_result "Search Testing" "WARNING" "Search returned status $response_code"
        fi
    else
        log_app_result "Search Testing" "WARNING" "Search endpoint not accessible"
    fi
    
    return 0
}

# Check admin interface
check_admin_interface() {
    echo -e "${BLUE}Checking Admin Interface...${NC}"
    
    local admin_url="${API_BASE_URL}/admin/"
    local response_code
    
    if response_code=$(curl -s -o /dev/null -w "%{http_code}" "$admin_url" --max-time 10 2>/dev/null); then
        if [[ "$response_code" == "200" || "$response_code" == "302" ]]; then
            log_app_result "Admin Interface" "SUCCESS" "Admin interface accessible"
        else
            log_app_result "Admin Interface" "WARNING" "Admin interface returned status $response_code"
        fi
    else
        log_app_result "Admin Interface" "WARNING" "Admin interface not accessible"
    fi
    
    return 0
}

# Robust Docker Compose service health check
check_docker_compose_services() {
    local check_type="${1:-all}"  # all, running, or specific_service
    local specific_service="${2:-}"
    
    local running_services=0
    local total_services=0
    local services_info=()
    
    # Try JSON format first (newer versions support this)
    local json_output
    if json_output=$(compose_exec ps --format json 2>/dev/null); then
        # Parse JSON output
        if command -v exec_jq &> /dev/null; then
            while IFS= read -r service_line; do
                if [[ -n "$service_line" ]]; then
                    local service_name=$(echo "$service_line" | exec_jq -r '.Name // .Service // "unknown"' 2>/dev/null || echo "unknown")
                    local service_state=$(echo "$service_line" | exec_jq -r '.State // .Status // "unknown"' 2>/dev/null || echo "unknown")
                    
                    services_info+=("$service_name:$service_state")
                    ((total_services++))
                    
                    if [[ "$service_state" =~ ^(Up|running|healthy) ]]; then
                        ((running_services++))
                    fi
                fi
            done <<< "$json_output"
        elif command -v jq &> /dev/null; then
            while IFS= read -r service_line; do
                if [[ -n "$service_line" ]]; then
                    local service_name=$(echo "$service_line" | jq -r '.Name // .Service // "unknown"' 2>/dev/null || echo "unknown")
                    local service_state=$(echo "$service_line" | jq -r '.State // .Status // "unknown"' 2>/dev/null || echo "unknown")
                    
                    services_info+=("$service_name:$service_state")
                    ((total_services++))
                    
                    if [[ "$service_state" =~ ^(Up|running|healthy) ]]; then
                        ((running_services++))
                    fi
                fi
            done <<< "$json_output"
        fi
    fi
    
    # Fallback to text parsing if JSON failed or jq unavailable
    if [[ $total_services -eq 0 ]]; then
        while read -r line; do
            # Skip header lines and empty lines
            if [[ -z "$line" ]] || [[ "$line" =~ ^(Name|----) ]]; then
                continue
            fi
            
            # Parse service name and status from text output
            # Format: NAME   COMMAND   SERVICE   STATUS   PORTS
            if [[ "$line" =~ ^[[:space:]]*([^[:space:]]+)[[:space:]]+.*[[:space:]](Up|Exit|Down|Restarting)[[:space:]] ]]; then
                local service_name="${BASH_REMATCH[1]}"
                local service_status="${BASH_REMATCH[2]}"
                
                services_info+=("$service_name:$service_status")
                ((total_services++))
                
                if [[ "$service_status" == "Up" ]]; then
                    ((running_services++))
                fi
            fi
        done < <(compose_exec ps 2>/dev/null || true)
    fi
    
    # Return results based on check type
    case "$check_type" in
        "all")
            echo "$running_services,$total_services"
            return $(( total_services > 0 && running_services == total_services ? 0 : 1 ))
            ;;
        "running")
            echo "$running_services"
            return $(( running_services > 0 ? 0 : 1 ))
            ;;
        "specific_service")
            if [[ -n "$specific_service" ]]; then
                for service_info in "${services_info[@]}"; do
                    if [[ "$service_info" =~ ^$specific_service:(.+)$ ]]; then
                        local status="${BASH_REMATCH[1]}"
                        echo "$status"
                        return $(( status =~ ^(Up|running|healthy) ? 0 : 1 ))
                    fi
                done
                echo "not_found"
                return 1
            else
                echo "service_name_required"
                return 1
            fi
            ;;
        "info")
            printf "%s\n" "${services_info[@]}"
            return 0
            ;;
        *)
            echo "invalid_check_type"
            return 1
            ;;
    esac
}

# Verify service health after deployment
verify_service_health() {
    echo -e "${BLUE}Verifying Service Health...${NC}"
    
    cd "$PROJECT_ROOT"
    
    # Use robust service check
    local service_check_result
    service_check_result=$(check_docker_compose_services "all")
    local check_exit_code=$?
    
    if [[ $check_exit_code -eq 0 ]]; then
        IFS=',' read -r running_services total_services <<< "$service_check_result"
        log_app_result "Service Health" "SUCCESS" "All $running_services services are running"
    else
        IFS=',' read -r running_services total_services <<< "$service_check_result"
        log_app_result "Service Health" "FAIL" "Only $running_services/$total_services services running"
        
        # Get detailed service info for debugging
        local service_details
        service_details=$(check_docker_compose_services "info")
        log_app_result "Service Details" "INFO" "Service states" "$service_details"
        return 1
    fi
    
    return 0
}

# Generate application summary
generate_application_summary() {
    echo -e "${BLUE}Generating Application Summary...${NC}"
    
    local duration=$(($(date +%s) - phase_start_time))
    
    # Use common helper to update phase summary with duration_seconds
    update_phase_summary "$APPLICATION_RESULTS" "$app_operations" "$app_successes" "$app_failures" "$duration"
    
    local success_rate=0
    if [[ $app_operations -gt 0 ]]; then
        success_rate=$(( (app_successes * 100) / app_operations ))
    fi
    
    log_app_result "Application Summary" "SUCCESS" "Phase 4 application deployment completed" "Success rate: ${success_rate}%"
    
    return 0
}

# Main execution
main() {
    local phase_start_time=$(date +%s)
    echo "Starting Phase 4: Application Deployment"
    echo
    
    # Initialize results file
    create_phase_result "4" "operations" "$APPLICATION_RESULTS"
    
    # Execute application deployment operations
    execute_django_migrations || {
        echo -e "${RED}✗ PHASE 4 FAILED: Django migrations failed${NC}"
        exit 1
    }
    
    register_normalized_models || {
        echo -e "${RED}✗ PHASE 4 FAILED: Model registration failed${NC}"
        exit 1
    }
    
    update_application_config || true  # Non-critical
    
    restart_services || {
        echo -e "${RED}✗ PHASE 4 FAILED: Service restart failed${NC}"
        exit 1
    }
    
    test_api_endpoints || {
        echo -e "${RED}✗ PHASE 4 FAILED: API testing failed${NC}"
        exit 1
    }
    
    test_search_functionality || true  # Non-critical
    check_admin_interface || true      # Non-critical
    
    verify_service_health || {
        echo -e "${RED}✗ PHASE 4 FAILED: Service health check failed${NC}"
        exit 1
    }
    
    generate_application_summary || true
    
    # Calculate execution time
    local phase_end_time=$(date +%s)
    local duration=$((phase_end_time - phase_start_time))
    local minutes=$((duration / 60))
    local seconds=$((duration % 60))
    
    echo
    echo "================================================="
    echo "PHASE 4 APPLICATION DEPLOYMENT SUMMARY"
    echo "================================================="
    echo "End Time: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "Duration: ${minutes}m ${seconds}s"
    echo "Total Operations: $app_operations"
    echo -e "${GREEN}Successes: $app_successes${NC}"
    echo -e "${RED}Failures: $app_failures${NC}"
    
    if [[ $app_failures -eq 0 ]]; then
        echo
        echo -e "${GREEN}✓ PHASE 4 COMPLETED SUCCESSFULLY${NC}"
        echo -e "${BLUE}➤ Application updated for normalized schema${NC}"
        echo -e "${BLUE}➤ Django migrations applied${NC}"
        echo -e "${BLUE}➤ Services restarted and healthy${NC}"
        echo -e "${BLUE}➤ Ready to proceed to Phase 5: Post-Deployment Validation${NC}"
        echo -e "${YELLOW}➤ System remains in maintenance mode${NC}"
    else
        echo
        echo -e "${RED}✗ PHASE 4 COMPLETED WITH FAILURES${NC}"
        echo -e "${YELLOW}⚠ Review application deployment failures${NC}"
        echo -e "${YELLOW}⚠ System remains in maintenance mode${NC}"
    fi
    
    echo
    echo "Application Results: $APPLICATION_RESULTS"
    echo "Phase Log: $PHASE_LOG"
    echo "================================================="
    
    # Exit with appropriate code
    if [[ $app_failures -gt 0 ]]; then
        exit 1
    else
        exit 0
    fi
}

# Script execution
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi