#!/bin/bash

# Phase 1: Pre-Deployment Validation Execution Script
# References: scripts/deploy/pre-deployment-validation.py
#           scripts/deploy/check-current-state.py
# Purpose: Execute comprehensive environment validation checks

set -euo pipefail

# Source common deployment functions and configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

# Configuration
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
DEPLOY_LOG_DIR="${DEPLOY_LOG_DIR:-$PROJECT_ROOT/logs/deployment}"
PHASE_LOG="$DEPLOY_LOG_DIR/phase-1-validation-$(date +%Y%m%d-%H%M%S).log"
VALIDATION_RESULTS="$DEPLOY_LOG_DIR/phase-1-results.json"

# Run preflight checks
preflight_checks || exit 1

# Logging setup
mkdir -p "$(dirname "$PHASE_LOG")"
exec > >(tee -a "$PHASE_LOG")
exec 2>&1

echo "================================================="
echo "PHASE 1: PRE-DEPLOYMENT VALIDATION"
echo "================================================="
echo "Start Time: $(date '+%Y-%m-%d %H:%M:%S')"
echo "Script: $0"
echo "Project Root: $PROJECT_ROOT"
echo "Database: $DB_NAME"
echo "Log File: $PHASE_LOG"
echo "================================================="
echo

# Validation functions
validation_passed=0
validation_failed=0
critical_failures=0

log_validation_result() {
    local test_name=$1
    local status=$2
    local message=$3
    local details=${4:-""}
    local duration=${5:-0}
    
    # Use common.sh helper to build JSON object safely
    local result_entry=$(build_json_object "$test_name" "$status" "$message" "$details" "$duration")
    
    # Initialize results file if it doesn't exist
    if [[ ! -f "$VALIDATION_RESULTS" ]]; then
        create_phase_result "1" "operations" "$VALIDATION_RESULTS"
    fi
    
    # Add result to JSON file using common helper
    append_json_array "$VALIDATION_RESULTS" "operations" "$result_entry"
    
    # Log to console with common logging function
    if [[ "$status" == "PASS" ]]; then
        log_common "SUCCESS" "$test_name - $message"
        ((validation_passed++))
    elif [[ "$status" == "FAIL" ]]; then
        log_common "ERROR" "$test_name - $message"
        if [[ -n "$details" ]]; then
            echo -e "  ${YELLOW}Details: $details${NC}"
        fi
        ((validation_failed++))
    elif [[ "$status" == "CRITICAL" ]]; then
        log_common "ERROR" "$test_name - $message"
        if [[ -n "$details" ]]; then
            echo -e "  ${YELLOW}Details: $details${NC}"
        fi
        ((critical_failures++))
    else
        echo -e "${YELLOW}⚠ WARNING${NC}: $test_name - $message"
    fi
}

# Dependencies validation
validate_dependencies() {
    echo -e "${BLUE}Validating Dependencies...${NC}"
    
    # Check jq availability
    if command -v jq &> /dev/null; then
        local jq_version=$(jq --version 2>&1 || echo "unknown")
        log_validation_result "jq Availability" "PASS" "jq is available" "Version: $jq_version"
    else
        log_validation_result "jq Availability" "CRITICAL" "jq is not installed or not in PATH" "jq is required for JSON processing in deployment scripts"
        return 1
    fi
    
    # Check curl availability
    if command -v curl &> /dev/null; then
        local curl_version=$(curl --version 2>&1 | head -1 || echo "unknown")
        log_validation_result "curl Availability" "PASS" "curl is available" "Version: $curl_version"
    else
        log_validation_result "curl Availability" "WARNING" "curl is not available" "API testing will be limited"
    fi
    
    # Check docker compose availability
    if [[ -n "$COMPOSE_CMD" ]]; then
        local compose_version=$($COMPOSE_CMD version 2>&1 || echo "unknown")
        log_validation_result "Docker Compose Availability" "PASS" "Docker Compose is available" "Version: $compose_version"
    else
        log_validation_result "Docker Compose Availability" "CRITICAL" "Docker Compose is not installed or not in PATH" "Docker Compose is required for service management"
        return 1
    fi
    
    # Check psql availability (for direct database operations)
    if command -v psql &> /dev/null; then
        local psql_version=$(psql --version 2>&1 || echo "unknown")
        log_validation_result "psql Availability" "PASS" "psql is available" "Version: $psql_version"
    else
        log_validation_result "psql Availability" "WARNING" "psql is not available" "Direct database operations will use docker exec"
    fi
    
    return 0
}

# Environment validation
validate_environment() {
    echo -e "${BLUE}Running Environment Validation...${NC}"
    
    # Check if we're in the correct directory
    if [[ ! -f "$PROJECT_ROOT/docker-compose.yml" ]]; then
        log_validation_result "Directory Check" "CRITICAL" "Not in project root directory" "docker-compose.yml not found"
        return 1
    fi
    log_validation_result "Directory Check" "PASS" "Correct project directory identified"
    
    # Check environment variables
    local required_vars=("DATABASE_URL" "DJANGO_SETTINGS_MODULE" "SECRET_KEY")
    local missing_vars=()
    
    for var in "${required_vars[@]}"; do
        if [[ -z "${!var:-}" ]]; then
            missing_vars+=("$var")
        fi
    done
    
    if [[ ${#missing_vars[@]} -gt 0 ]]; then
        log_validation_result "Environment Variables" "CRITICAL" "Required environment variables missing" "${missing_vars[*]}"
        return 1
    fi
    log_validation_result "Environment Variables" "PASS" "All required environment variables set"
    
    # Check Python virtual environment
    if [[ -n "${VIRTUAL_ENV:-}" ]]; then
        log_validation_result "Python Environment" "PASS" "Virtual environment active: $VIRTUAL_ENV"
    else
        log_validation_result "Python Environment" "WARNING" "No virtual environment detected"
    fi
    
    return 0
}

# Service health validation
validate_service_health() {
    echo -e "${BLUE}Running Service Health Checks...${NC}"
    
    # Check Docker
    if ! command -v docker &> /dev/null; then
        log_validation_result "Docker Available" "CRITICAL" "Docker not installed or not in PATH"
        return 1
    fi
    log_validation_result "Docker Available" "PASS" "Docker is installed"
    
    if ! docker info &> /dev/null; then
        log_validation_result "Docker Running" "CRITICAL" "Docker daemon not running"
        return 1
    fi
    log_validation_result "Docker Running" "PASS" "Docker daemon is running"
    
    # Check Docker Compose
    if [[ -z "$COMPOSE_CMD" ]]; then
        log_validation_result "Docker Compose" "CRITICAL" "Docker Compose not installed"
        return 1
    fi
    log_validation_result "Docker Compose" "PASS" "Docker Compose is available ($COMPOSE_CMD)"
    
    # Check Docker Compose services
    cd "$PROJECT_ROOT"
    
    local unhealthy_services=()
    local healthy_services=()
    
    # Get service status using detected compose command
    while IFS= read -r line; do
        if [[ "$line" =~ ^[[:space:]]*([^[:space:]]+)[[:space:]]+.*[[:space:]]+Up[[:space:]] ]]; then
            healthy_services+=("${BASH_REMATCH[1]}")
        elif [[ "$line" =~ ^[[:space:]]*([^[:space:]]+)[[:space:]] ]]; then
            unhealthy_services+=("${BASH_REMATCH[1]}")
        fi
    done < <($COMPOSE_CMD ps 2>/dev/null || true)
    
    if [[ ${#unhealthy_services[@]} -gt 0 ]]; then
        log_validation_result "Service Health" "CRITICAL" "Unhealthy services detected" "${unhealthy_services[*]}"
        return 1
    fi
    
    if [[ ${#healthy_services[@]} -eq 0 ]]; then
        log_validation_result "Service Health" "CRITICAL" "No running services detected" "docker-compose ps returned no services"
        return 1
    fi
    
    log_validation_result "Service Health" "PASS" "${#healthy_services[@]} services running" "${healthy_services[*]}"
    return 0
}

# Database connectivity and performance
validate_database() {
    echo -e "${BLUE}Running Database Validation...${NC}"
    
    # Test basic connectivity
    if ! $COMPOSE_CMD exec -T db pg_isready -q; then
        log_validation_result "Database Connectivity" "CRITICAL" "Database not responding"
        return 1
    fi
    log_validation_result "Database Connectivity" "PASS" "Database is responding"
    
    # Test database queries
    local query_result
    if query_result=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c "SELECT 1;" 2>&1); then
        log_validation_result "Database Queries" "PASS" "Basic queries working"
    else
        log_validation_result "Database Queries" "CRITICAL" "Database query failed" "$query_result"
        return 1
    fi
    
    # Check PostGIS extension
    if $COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c "SELECT PostGIS_version();" &>/dev/null; then
        log_validation_result "PostGIS Extension" "PASS" "PostGIS extension available"
    else
        log_validation_result "PostGIS Extension" "CRITICAL" "PostGIS extension not available"
        return 1
    fi
    
    # Check database size and performance
    local db_size
    if db_size=$($COMPOSE_CMD exec -T db psql -U "$DB_USER" -d "$DB_NAME" -t -c "SELECT pg_size_pretty(pg_database_size('$DB_NAME'));" 2>/dev/null | xargs); then
        log_validation_result "Database Size" "PASS" "Current database size: $db_size"
    else
        log_validation_result "Database Size" "WARNING" "Could not determine database size"
    fi
    
    return 0
}

# API endpoints validation
validate_api_health() {
    echo -e "${BLUE}Running API Health Validation...${NC}"
    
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
    
    if [[ ${#failed_endpoints[@]} -gt 0 ]]; then
        log_validation_result "API Health" "FAIL" "API endpoints failing" "${failed_endpoints[*]}"
        return 1
    fi
    
    log_validation_result "API Health" "PASS" "All API endpoints responding" "${passed_endpoints[*]}"
    return 0
}

# Backup system validation
validate_backup_system() {
    echo -e "${BLUE}Running Backup System Validation...${NC}"
    
    local backup_script="$PROJECT_ROOT/scripts/backup_database.sh"
    
    # Check if backup script exists
    if [[ ! -f "$backup_script" ]]; then
        log_validation_result "Backup Script" "CRITICAL" "Backup script not found" "$backup_script"
        return 1
    fi
    log_validation_result "Backup Script" "PASS" "Backup script exists"
    
    # Check if backup script is executable
    if [[ ! -x "$backup_script" ]]; then
        chmod +x "$backup_script"
        log_validation_result "Backup Script Permissions" "WARNING" "Fixed backup script permissions"
    else
        log_validation_result "Backup Script Permissions" "PASS" "Backup script is executable"
    fi
    
    # Test backup system
    if bash "$backup_script" --test-only &>/dev/null; then
        log_validation_result "Backup System Test" "PASS" "Backup system test successful"
    else
        log_validation_result "Backup System Test" "CRITICAL" "Backup system test failed"
        return 1
    fi
    
    # Check backup storage space
    local backup_dir="/tmp/deployment-backups"
    mkdir -p "$backup_dir"
    
    local available_space
    if available_space=$(df "$backup_dir" | tail -1 | awk '{print $4}'); then
        local available_gb=$((available_space / 1024 / 1024))
        if [[ $available_gb -lt 10 ]]; then
            log_validation_result "Backup Storage" "CRITICAL" "Insufficient backup storage space" "${available_gb}GB available"
            return 1
        else
            log_validation_result "Backup Storage" "PASS" "Adequate backup storage space" "${available_gb}GB available"
        fi
    else
        log_validation_result "Backup Storage" "WARNING" "Could not check backup storage space"
    fi
    
    return 0
}

# Deployment scripts validation
validate_deployment_scripts() {
    echo -e "${BLUE}Running Deployment Scripts Validation...${NC}"
    
    local required_scripts=(
        "scripts/deploy/database-migration.sql"
        "scripts/deploy/production-deployment.sh"
        "scripts/deploy/rollback-procedures.sh"
        "scripts/deploy/post-deployment-validation.py"
        "scripts/monitoring/deployment-monitoring.py"
    )
    
    local missing_scripts=()
    local present_scripts=()
    
    for script in "${required_scripts[@]}"; do
        local script_path="$PROJECT_ROOT/$script"
        if [[ -f "$script_path" ]]; then
            present_scripts+=("$script")
        else
            missing_scripts+=("$script")
        fi
    done
    
    if [[ ${#missing_scripts[@]} -gt 0 ]]; then
        log_validation_result "Deployment Scripts" "CRITICAL" "Required deployment scripts missing" "${missing_scripts[*]}"
        return 1
    fi
    
    log_validation_result "Deployment Scripts" "PASS" "All deployment scripts present" "${present_scripts[*]}"
    
    # Check Django management commands
    local django_commands=(
        "gis_data_platform/api/datasets/management/commands/deploy_normalized_schema.py"
        "gis_data_platform/api/datasets/management/commands/migrate_to_normalized_schema.py"
    )
    
    local missing_commands=()
    local present_commands=()
    
    for command in "${django_commands[@]}"; do
        local command_path="$PROJECT_ROOT/$command"
        if [[ -f "$command_path" ]]; then
            present_commands+=("$(basename "$command")")
        else
            missing_commands+=("$(basename "$command")")
        fi
    done
    
    if [[ ${#missing_commands[@]} -gt 0 ]]; then
        log_validation_result "Django Commands" "CRITICAL" "Required Django commands missing" "${missing_commands[*]}"
        return 1
    fi
    
    log_validation_result "Django Commands" "PASS" "All Django commands present" "${present_commands[*]}"
    return 0
}

# Documentation completeness check
validate_documentation() {
    echo -e "${BLUE}Running Documentation Validation...${NC}"
    
    local required_docs=(
        "docs/database-normalization/README.md"
        "docs/deployment/production-deployment-plan.md"
        "docs/deployment/deployment-checklist.md"
    )
    
    local missing_docs=()
    local present_docs=()
    
    for doc in "${required_docs[@]}"; do
        local doc_path="$PROJECT_ROOT/$doc"
        if [[ -f "$doc_path" ]]; then
            present_docs+=("$doc")
        else
            missing_docs+=("$doc")
        fi
    done
    
    if [[ ${#missing_docs[@]} -gt 0 ]]; then
        log_validation_result "Documentation" "WARNING" "Some documentation missing" "${missing_docs[*]}"
    else
        log_validation_result "Documentation" "PASS" "All required documentation present" "${present_docs[*]}"
    fi
    
    return 0
}

# Team readiness validation
validate_team_readiness() {
    echo -e "${BLUE}Running Team Readiness Validation...${NC}"
    
    # Check if emergency contacts are configured
    local contact_vars=("EMERGENCY_CONTACT_1" "EMERGENCY_CONTACT_2")
    local missing_contacts=()
    
    for var in "${contact_vars[@]}"; do
        if [[ -z "${!var:-}" ]]; then
            missing_contacts+=("$var")
        fi
    done
    
    if [[ ${#missing_contacts[@]} -gt 0 ]]; then
        log_validation_result "Emergency Contacts" "WARNING" "Emergency contacts not configured" "${missing_contacts[*]}"
    else
        log_validation_result "Emergency Contacts" "PASS" "Emergency contacts configured"
    fi
    
    # Check deployment checklist exists and is recent
    local checklist_path="$PROJECT_ROOT/docs/deployment/deployment-checklist.md"
    if [[ -f "$checklist_path" ]]; then
        local checklist_age=$(($(date +%s) - $(stat -c %Y "$checklist_path")))
        if [[ $checklist_age -gt $((30 * 24 * 60 * 60)) ]]; then  # 30 days
            log_validation_result "Deployment Checklist" "WARNING" "Deployment checklist is older than 30 days"
        else
            log_validation_result "Deployment Checklist" "PASS" "Deployment checklist is current"
        fi
    else
        log_validation_result "Deployment Checklist" "WARNING" "Deployment checklist not found"
    fi
    
    return 0
}

# Risk assessment and recommendation generation
generate_risk_assessment() {
    echo -e "${BLUE}Generating Risk Assessment...${NC}"
    
    local risk_level="LOW"
    local blocking_issues=0
    
    # Count critical failures
    if [[ $critical_failures -gt 0 ]]; then
        risk_level="CRITICAL"
        blocking_issues=$critical_failures
    elif [[ $validation_failed -gt 3 ]]; then
        risk_level="HIGH"
    elif [[ $validation_failed -gt 0 ]]; then
        risk_level="MEDIUM"
    fi
    
    # Generate recommendations
    local recommendations=()
    
    if [[ $critical_failures -gt 0 ]]; then
        recommendations+=(
            "STOP: Critical failures must be resolved before deployment"
            "Review and fix all critical issues identified"
            "Re-run Phase 1 validation after fixes"
        )
    elif [[ $validation_failed -gt 0 ]]; then
        recommendations+=(
            "CAUTION: Review all failed validations carefully"
            "Consider fixing non-critical issues before proceeding"
            "Ensure team is ready for troubleshooting during deployment"
        )
    else
        recommendations+=(
            "PROCEED: All validations passed successfully"
            "System appears ready for deployment"
            "Continue to Phase 2: Backup Creation"
        )
    fi
    
    # Update results file with risk assessment
    local temp_file=$(mktemp)
    jq --arg risk_level "$risk_level" \
       --arg blocking_issues "$blocking_issues" \
       --argjson recommendations "$(printf '%s\n' "${recommendations[@]}" | jq -R . | jq -s .)" \
       '.risk_assessment = {
          "level": $risk_level,
          "blocking_issues": ($blocking_issues | tonumber),
          "recommendations": $recommendations
        }' \
       "$VALIDATION_RESULTS" > "$temp_file"
    mv "$temp_file" "$VALIDATION_RESULTS"
    
    log_validation_result "Risk Assessment" "INFO" "Risk level: $risk_level" "Blocking issues: $blocking_issues"
    
    return 0
}

# Generate Go/No-Go decision
generate_go_nogo_decision() {
    echo -e "${BLUE}Generating Go/No-Go Decision...${NC}"
    
    local decision="GO"
    local decision_rationale=""
    
    if [[ $critical_failures -gt 0 ]]; then
        decision="NO-GO"
        decision_rationale="Critical failures prevent safe deployment"
    elif [[ $validation_failed -gt 5 ]]; then
        decision="NO-GO"
        decision_rationale="Too many validation failures for safe deployment"
    else
        decision="GO"
        decision_rationale="All critical validations passed, system ready for deployment"
    fi
    
    # Update results file with decision
    local temp_file=$(mktemp)
    jq --arg decision "$decision" \
       --arg rationale "$decision_rationale" \
       --arg timestamp "$(date -Iseconds)" \
       '.go_no_go = {
          "decision": $decision,
          "rationale": $rationale,
          "timestamp": $timestamp
        }' \
       "$VALIDATION_RESULTS" > "$temp_file"
    mv "$temp_file" "$VALIDATION_RESULTS"
    
    if [[ "$decision" == "GO" ]]; then
        log_validation_result "Go/No-Go Decision" "PASS" "$decision - $decision_rationale"
    else
        log_validation_result "Go/No-Go Decision" "CRITICAL" "$decision - $decision_rationale"
    fi
    
    return 0
}

# Current state analysis integration
run_current_state_analysis() {
    echo -e "${BLUE}Running Current State Analysis...${NC}"
    
    if python "$SCRIPT_DIR/check-current-state.py" --output "$VALIDATION_RESULTS.state"; then
        log_validation_result "Current State Analysis" "PASS" "System state analysis completed"
        
        # Merge state analysis into validation results
        local temp_file=$(mktemp)
        jq -s '.[0] * .[1]' "$VALIDATION_RESULTS" "$VALIDATION_RESULTS.state" > "$temp_file"
        mv "$temp_file" "$VALIDATION_RESULTS"
        rm -f "$VALIDATION_RESULTS.state"
        
    else
        local exit_code=$?
        if [[ $exit_code -eq 1 ]]; then
            log_validation_result "Current State Analysis" "CRITICAL" "System not ready for deployment"
            return 1
        elif [[ $exit_code -eq 2 ]]; then
            log_validation_result "Current State Analysis" "WARNING" "System ready with caution"
        else
            log_validation_result "Current State Analysis" "FAIL" "State analysis failed"
            return 1
        fi
    fi
    
    return 0
}

# Generate comprehensive validation report
generate_validation_report() {
    echo -e "${BLUE}Generating Validation Report...${NC}"
    
    local total_validations=$((validation_passed + validation_failed + critical_failures))
    local success_rate=0
    
    if [[ $total_validations -gt 0 ]]; then
        success_rate=$(( (validation_passed * 100) / total_validations ))
    fi
    
    # Update final statistics in results file
    local temp_file=$(mktemp)
    jq --arg total "$total_validations" \
       --arg passed "$validation_passed" \
       --arg failed "$validation_failed" \
       --arg critical "$critical_failures" \
       --arg success_rate "$success_rate" \
       --arg end_time "$(date -Iseconds)" \
       '.summary = {
          "total_validations": ($total | tonumber),
          "passed": ($passed | tonumber),
          "failed": ($failed | tonumber),
          "critical": ($critical | tonumber),
          "success_rate": ($success_rate | tonumber),
          "end_time": $end_time
        }' \
       "$VALIDATION_RESULTS" > "$temp_file"
    mv "$temp_file" "$VALIDATION_RESULTS"
    
    log_validation_result "Validation Summary" "INFO" "Phase 1 validation completed" "Success rate: ${success_rate}%"
    
    return 0
}

# Main execution
main() {
    local phase_start_time=$(date +%s)
    echo "Starting Phase 1: Pre-Deployment Validation"
    echo
    
    # Initialize results file
    echo '{"phase":"1","start_time":"'$(date -Iseconds)'","operations":[]}' > "$VALIDATION_RESULTS"
    
    # Run all validation modules
    validate_dependencies || true
    validate_environment || true
    validate_service_health || true
    validate_database || true
    validate_api_health || true
    validate_backup_system || true
    validate_deployment_scripts || true
    validate_documentation || true
    validate_team_readiness || true
    run_current_state_analysis || true
    generate_risk_assessment || true
    generate_go_nogo_decision || true
    generate_validation_report || true
    
    # Calculate execution time
    local phase_end_time=$(date +%s)
    local duration=$((phase_end_time - phase_start_time))
    local minutes=$((duration / 60))
    local seconds=$((duration % 60))
    
    echo
    echo "================================================="
    echo "PHASE 1 VALIDATION SUMMARY"
    echo "================================================="
    echo "End Time: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "Duration: ${minutes}m ${seconds}s"
    echo "Total Validations: $((validation_passed + validation_failed + critical_failures))"
    echo -e "${GREEN}Passed: $validation_passed${NC}"
    echo -e "${YELLOW}Failed: $validation_failed${NC}"
    echo -e "${RED}Critical: $critical_failures${NC}"
    echo
    
    # Show Go/No-Go decision
    local decision
    decision=$(jq -r '.go_no_go.decision // "UNKNOWN"' "$VALIDATION_RESULTS")
    local rationale
    rationale=$(jq -r '.go_no_go.rationale // "No rationale available"' "$VALIDATION_RESULTS")
    
    if [[ "$decision" == "GO" ]]; then
        echo -e "${GREEN}✓ GO/NO-GO DECISION: $decision${NC}"
        echo -e "${GREEN}Rationale: $rationale${NC}"
        echo
        echo -e "${GREEN}✓ PHASE 1 COMPLETED SUCCESSFULLY${NC}"
        echo -e "${BLUE}➤ Ready to proceed to Phase 2: Backup Creation${NC}"
    else
        echo -e "${RED}✗ GO/NO-GO DECISION: $decision${NC}"
        echo -e "${RED}Rationale: $rationale${NC}"
        echo
        echo -e "${RED}✗ PHASE 1 FAILED${NC}"
        echo -e "${YELLOW}➤ Resolve critical issues before proceeding${NC}"
    fi
    
    echo
    echo "Validation Results: $VALIDATION_RESULTS"
    echo "Phase Log: $PHASE_LOG"
    echo "================================================="
    
    # Exit with appropriate code
    if [[ $critical_failures -gt 0 ]]; then
        exit 1
    elif [[ $validation_failed -gt 5 ]]; then
        exit 1
    else
        exit 0
    fi
}

# Script execution
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi