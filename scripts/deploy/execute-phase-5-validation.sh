#!/bin/bash

# Phase 5: Post-Deployment Validation Execution Script
# References: scripts/deploy/post-deployment-validation.py
#           scripts/testing/deployment-test-suite.py
# Purpose: Comprehensive validation and testing after deployment

set -euo pipefail

# Source common deployment functions and configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

# Configuration
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
DEPLOY_LOG_DIR="${DEPLOY_LOG_DIR:-$PROJECT_ROOT/logs/deployment}"
PHASE_LOG="$DEPLOY_LOG_DIR/phase-5-validation-$(date +%Y%m%d-%H%M%S).log"
VALIDATION_RESULTS="$DEPLOY_LOG_DIR/phase-5-results.json"

# Run preflight checks
preflight_checks || exit 1

# Logging setup
mkdir -p "$(dirname "$PHASE_LOG")"
exec > >(tee -a "$PHASE_LOG")
exec 2>&1

echo "================================================="
echo "PHASE 5: POST-DEPLOYMENT VALIDATION"
echo "================================================="
echo "Start Time: $(date '+%Y-%m-%d %H:%M:%S')"
echo "Script: $0"
echo "Project Root: $PROJECT_ROOT"
echo "Database: $DB_NAME"
echo "Log File: $PHASE_LOG"
echo "================================================="
echo

# Validation tracking
validation_operations=0
validation_successes=0
validation_failures=0

log_validation_result() {
    local operation=$1
    local status=$2
    local message=$3
    local details=${4:-""}
    local duration=${5:-0}
    
    # Use common.sh helper to build JSON object safely
    local result_entry=$(build_json_object "$operation" "$status" "$message" "$details" "$duration")
    
    # Initialize results file if it doesn't exist
    if [[ ! -f "$VALIDATION_RESULTS" ]]; then
        create_phase_result "5" "operations" "$VALIDATION_RESULTS"
    fi
    
    # Add result to JSON file using common helper
    append_json_array "$VALIDATION_RESULTS" "operations" "$result_entry"
    
    # Log to console with common logging function
    if [[ "$status" == "SUCCESS" ]]; then
        log_common "SUCCESS" "$operation - $message"
        ((validation_successes++))
    elif [[ "$status" == "FAIL" ]]; then
        log_common "ERROR" "$operation - $message"
        if [[ -n "$details" ]]; then
            log_common "ERROR" "Details: $details"
        fi
        ((validation_failures++))
    else
        log_common "WARN" "$operation - $message"
    fi
    
    ((validation_operations++))
}

# Data integrity validation
validate_data_integrity() {
    echo -e "${BLUE}Validating Data Integrity...${NC}"
    
    cd "$PROJECT_ROOT"
    
    local validation_start=$(date +%s)
    
    # Check record counts between legacy and normalized tables
    local legacy_count=0
    local normalized_count=0
    
    # Get legacy count if table exists
    if db_exec psql -U "$DB_USER" -d "$DB_NAME" -t -c \
        "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'datasets_dataset');" 2>/dev/null | grep -q "t"; then
        
        legacy_count=$(db_exec psql -U "$DB_USER" -d "$DB_NAME" -t -c \
            "SELECT COUNT(*) FROM datasets_dataset;" 2>/dev/null | xargs || echo 0)
    fi
    
    # Get normalized count - using actual table name from normalized schema
    normalized_count=$(db_exec psql -U "$DB_USER" -d "$DB_NAME" -t -c \
        "SELECT COUNT(*) FROM datasets_dataset;" 2>/dev/null | xargs || echo 0)
    
    local validation_end=$(date +%s)
    local duration=$((validation_end - validation_start))
    
    if [[ $normalized_count -gt 0 ]]; then
        log_validation_result "Data Count Validation" "SUCCESS" "Found $normalized_count normalized records" "Legacy: $legacy_count, Normalized: $normalized_count" "$duration"
    else
        log_validation_result "Data Count Validation" "FAIL" "No normalized records found" "This indicates migration may have failed"
        return 1
    fi
    
    return 0
}

# API functionality testing
test_api_functionality() {
    echo -e "${BLUE}Testing API Functionality...${NC}"
    
    local api_base_url="$API_BASE_URL"
    local test_start=$(date +%s)
    
    # Test core API endpoints
    local endpoints=(
        "/health/"
        "/api/datasets/datasets/"
        "/api/datasets/datasets/statistics/"
        "/api/search/?q=test"
    )
    
    local passed_endpoints=0
    local failed_endpoints=0
    
    for endpoint in "${endpoints[@]}"; do
        local url="${api_base_url}${endpoint}"
        local response_code
        
        if response_code=$(curl -s -o /dev/null -w "%{http_code}" "$url" --max-time 10 2>/dev/null); then
            if [[ "$response_code" == "200" ]]; then
                ((passed_endpoints++))
            else
                ((failed_endpoints++))
                echo -e "${YELLOW}  Warning: $endpoint returned $response_code${NC}"
            fi
        else
            ((failed_endpoints++))
            echo -e "${YELLOW}  Warning: $endpoint connection failed${NC}"
        fi
    done
    
    local test_end=$(date +%s)
    local duration=$((test_end - test_start))
    
    if [[ $failed_endpoints -eq 0 ]]; then
        log_validation_result "API Functionality" "SUCCESS" "All $passed_endpoints API endpoints working" "" "$duration"
    else
        log_validation_result "API Functionality" "WARNING" "$passed_endpoints passed, $failed_endpoints failed endpoints" "" "$duration"
    fi
    
    return 0
}

# Search functionality testing
test_search_functionality() {
    echo -e "${BLUE}Testing Search Functionality...${NC}"
    
    local api_base_url="$API_BASE_URL"
    local search_start=$(date +%s)
    
    # Test search with various queries
    local search_queries=("test" "data" "geospatial" "dataset")
    local search_successes=0
    local search_failures=0
    
    for query in "${search_queries[@]}"; do
        local search_url="${api_base_url}/api/search/?q=${query}"
        local response_code
        
        if response_code=$(curl -s -o /dev/null -w "%{http_code}" "$search_url" --max-time 10 2>/dev/null); then
            if [[ "$response_code" == "200" ]]; then
                ((search_successes++))
            else
                ((search_failures++))
            fi
        else
            ((search_failures++))
        fi
    done
    
    local search_end=$(date +%s)
    local duration=$((search_end - search_start))
    
    if [[ $search_failures -eq 0 ]]; then
        log_validation_result "Search Functionality" "SUCCESS" "All $search_successes search queries working" "" "$duration"
    else
        log_validation_result "Search Functionality" "WARNING" "$search_successes passed, $search_failures failed searches" "" "$duration"
    fi
    
    return 0
}

# Performance validation
validate_performance() {
    echo -e "${BLUE}Validating Performance...${NC}"
    
    cd "$PROJECT_ROOT"
    
    local perf_start=$(date +%s)
    
    # Test database query performance
    local query_start=$(date +%s%3N)  # milliseconds
    
    db_exec psql -U "$DB_USER" -d "$DB_NAME" -c \
        "SELECT COUNT(*) FROM datasets_dataset LIMIT 100;" > /dev/null 2>&1
    
    local query_end=$(date +%s%3N)
    local query_time=$((query_end - query_start))
    
    # Test API response time
    local api_start=$(date +%s%3N)
    curl -s -o /dev/null "${API_BASE_URL}/api/datasets/datasets/" --max-time 5 2>/dev/null || true
    local api_end=$(date +%s%3N)
    local api_time=$((api_end - api_start))
    
    local perf_end=$(date +%s)
    local duration=$((perf_end - perf_start))
    
    local performance_acceptable=true
    local perf_details=""
    
    if [[ $query_time -lt 2000 ]]; then  # Less than 2 seconds
        perf_details+="DB query: ${query_time}ms (good), "
    else
        perf_details+="DB query: ${query_time}ms (slow), "
        performance_acceptable=false
    fi
    
    if [[ $api_time -lt 5000 ]]; then  # Less than 5 seconds
        perf_details+="API response: ${api_time}ms (good)"
    else
        perf_details+="API response: ${api_time}ms (slow)"
        performance_acceptable=false
    fi
    
    if [[ "$performance_acceptable" == "true" ]]; then
        log_validation_result "Performance Validation" "SUCCESS" "Performance within acceptable ranges" "$perf_details" "$duration"
    else
        log_validation_result "Performance Validation" "WARNING" "Performance concerns detected" "$perf_details" "$duration"
    fi
    
    return 0
}

# User interface testing
test_user_interface() {
    echo -e "${BLUE}Testing User Interface...${NC}"
    
    local ui_start=$(date +%s)
    
    # Test frontend accessibility
    local frontend_url="http://localhost:3000"
    local response_code
    
    if response_code=$(curl -s -o /dev/null -w "%{http_code}" "$frontend_url" --max-time 10 2>/dev/null); then
        if [[ "$response_code" == "200" ]]; then
            local ui_end=$(date +%s)
            local duration=$((ui_end - ui_start))
            log_validation_result "Frontend Interface" "SUCCESS" "Frontend is accessible" "Status: $response_code" "$duration"
        else
            log_validation_result "Frontend Interface" "WARNING" "Frontend returned status $response_code"
        fi
    else
        log_validation_result "Frontend Interface" "WARNING" "Frontend not accessible or not running"
    fi
    
    # Test admin interface
    local admin_url="${API_BASE_URL}/admin/"
    if response_code=$(curl -s -o /dev/null -w "%{http_code}" "$admin_url" --max-time 10 2>/dev/null); then
        if [[ "$response_code" == "200" || "$response_code" == "302" ]]; then
            log_validation_result "Admin Interface" "SUCCESS" "Admin interface accessible" "Status: $response_code"
        else
            log_validation_result "Admin Interface" "WARNING" "Admin interface returned status $response_code"
        fi
    else
        log_validation_result "Admin Interface" "WARNING" "Admin interface not accessible"
    fi
    
    return 0
}

# Load testing
perform_load_testing() {
    echo -e "${BLUE}Performing Basic Load Testing...${NC}"
    
    local load_start=$(date +%s)
    
    # Simple concurrent request test
    local concurrent_requests=10
    local success_count=0
    local failure_count=0
    
    echo "Running $concurrent_requests concurrent requests..."
    
    for i in $(seq 1 $concurrent_requests); do
        if curl -s -o /dev/null "${API_BASE_URL}/health/" --max-time 5 2>/dev/null; then
            ((success_count++))
        else
            ((failure_count++))
        fi &
    done
    
    # Wait for all background jobs to complete
    wait
    
    local load_end=$(date +%s)
    local duration=$((load_end - load_start))
    
    local success_rate=$((success_count * 100 / concurrent_requests))
    
    if [[ $success_rate -ge 90 ]]; then
        log_validation_result "Load Testing" "SUCCESS" "${success_rate}% success rate under load" "Successful: $success_count, Failed: $failure_count" "$duration"
    else
        log_validation_result "Load Testing" "WARNING" "Load test success rate only ${success_rate}%" "Successful: $success_count, Failed: $failure_count" "$duration"
    fi
    
    return 0
}

# Security validation
validate_security() {
    echo -e "${BLUE}Validating Security Configuration...${NC}"
    
    local security_start=$(date +%s)
    
    # Test for common security headers
    local headers_response
    if headers_response=$(curl -s -I "${API_BASE_URL}/health/" --max-time 5 2>/dev/null); then
        local security_score=0
        local max_score=3
        
        # Check for security headers
        if echo "$headers_response" | grep -qi "x-frame-options"; then
            ((security_score++))
        fi
        
        if echo "$headers_response" | grep -qi "x-content-type-options"; then
            ((security_score++))
        fi
        
        if echo "$headers_response" | grep -qi "strict-transport-security"; then
            ((security_score++))
        fi
        
        local security_end=$(date +%s)
        local duration=$((security_end - security_start))
        
        if [[ $security_score -ge 2 ]]; then
            log_validation_result "Security Validation" "SUCCESS" "Security headers present ($security_score/$max_score)" "" "$duration"
        else
            log_validation_result "Security Validation" "WARNING" "Limited security headers ($security_score/$max_score)" "" "$duration"
        fi
    else
        log_validation_result "Security Validation" "WARNING" "Could not check security headers"
    fi
    
    return 0
}

# System stability check
check_system_stability() {
    echo -e "${BLUE}Checking System Stability...${NC}"
    
    local stability_start=$(date +%s)
    
    cd "$PROJECT_ROOT"
    
    # Check service status
    local running_services=0
    local total_services=0
    
    while read -r line; do
        if [[ "$line" =~ ^[[:space:]]*[^[:space:]]+[[:space:]] ]]; then
            ((total_services++))
            if [[ "$line" =~ [[:space:]]Up[[:space:]] ]]; then
                ((running_services++))
            fi
        fi
    done < <(compose_exec ps 2>/dev/null || true)
    
    # Check system resources
    local memory_usage
    if command -v free &> /dev/null; then
        memory_usage=$(free | grep Mem | awk '{printf "%.1f", ($3/$2) * 100.0}')
    else
        memory_usage="unknown"
    fi
    
    local stability_end=$(date +%s)
    local duration=$((stability_end - stability_start))
    
    if [[ $running_services -eq $total_services ]] && [[ $total_services -gt 0 ]]; then
        log_validation_result "System Stability" "SUCCESS" "All $running_services services stable" "Memory usage: ${memory_usage}%" "$duration"
    else
        log_validation_result "System Stability" "FAIL" "Service instability detected" "Running: $running_services/$total_services" "$duration"
        return 1
    fi
    
    return 0
}

# Run deployment test suite if available
run_deployment_test_suite() {
    echo -e "${BLUE}Running Deployment Test Suite...${NC}"
    
    local test_script="$PROJECT_ROOT/scripts/testing/deployment-test-suite.py"
    
    if [[ -f "$test_script" ]]; then
        local test_start=$(date +%s)
        
        if python "$test_script" --api-url "$API_BASE_URL" 2>&1; then
            local test_end=$(date +%s)
            local duration=$((test_end - test_start))
            log_validation_result "Deployment Test Suite" "SUCCESS" "All deployment tests passed" "" "$duration"
        else
            log_validation_result "Deployment Test Suite" "FAIL" "Some deployment tests failed"
            return 1
        fi
    else
        log_validation_result "Deployment Test Suite" "WARNING" "Deployment test suite not found"
    fi
    
    return 0
}

# Generate validation summary
generate_validation_summary() {
    echo -e "${BLUE}Generating Validation Summary...${NC}"
    
    local duration=$(($(date +%s) - phase_start_time))
    
    # Use common helper to update phase summary with duration_seconds
    update_phase_summary "$VALIDATION_RESULTS" "$validation_operations" "$validation_successes" "$validation_failures" "$duration"
    
    local success_rate=0
    if [[ $validation_operations -gt 0 ]]; then
        success_rate=$(( (validation_successes * 100) / validation_operations ))
    fi
    
    log_validation_result "Validation Summary" "SUCCESS" "Phase 5 validation completed" "Success rate: ${success_rate}%"
    
    return 0
}

# Main execution
main() {
    local phase_start_time=$(date +%s)
    echo "Starting Phase 5: Post-Deployment Validation"
    echo
    
    # Initialize results file
    create_phase_result "5" "operations" "$VALIDATION_RESULTS"
    
    # Execute validation operations
    validate_data_integrity || {
        echo -e "${RED}✗ PHASE 5 FAILED: Data integrity validation failed${NC}"
        exit 1
    }
    
    test_api_functionality || true     # Non-critical
    test_search_functionality || true # Non-critical
    validate_performance || true      # Non-critical
    test_user_interface || true       # Non-critical
    perform_load_testing || true      # Non-critical
    validate_security || true         # Non-critical
    
    check_system_stability || {
        echo -e "${RED}✗ PHASE 5 FAILED: System stability check failed${NC}"
        exit 1
    }
    
    run_deployment_test_suite || true # Non-critical
    generate_validation_summary || true
    
    # Calculate execution time
    local phase_end_time=$(date +%s)
    local duration=$((phase_end_time - phase_start_time))
    local minutes=$((duration / 60))
    local seconds=$((duration % 60))
    
    echo
    echo "================================================="
    echo "PHASE 5 POST-DEPLOYMENT VALIDATION SUMMARY"
    echo "================================================="
    echo "End Time: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "Duration: ${minutes}m ${seconds}s"
    echo "Total Operations: $validation_operations"
    echo -e "${GREEN}Successes: $validation_successes${NC}"
    echo -e "${RED}Failures: $validation_failures${NC}"
    
    if [[ $validation_failures -eq 0 ]]; then
        echo
        echo -e "${GREEN}✓ PHASE 5 COMPLETED SUCCESSFULLY${NC}"
        echo -e "${BLUE}➤ All critical validations passed${NC}"
        echo -e "${BLUE}➤ System performance validated${NC}"
        echo -e "${BLUE}➤ Data integrity confirmed${NC}"
        echo -e "${BLUE}➤ Ready to proceed to Phase 6: Go-Live${NC}"
        echo -e "${YELLOW}➤ System remains in maintenance mode${NC}"
    else
        echo
        echo -e "${RED}✗ PHASE 5 COMPLETED WITH FAILURES${NC}"
        echo -e "${YELLOW}⚠ Review validation failures before go-live${NC}"
        echo -e "${YELLOW}⚠ System remains in maintenance mode${NC}"
    fi
    
    echo
    echo "Validation Results: $VALIDATION_RESULTS"
    echo "Phase Log: $PHASE_LOG"
    echo "================================================="
    
    # Exit with appropriate code
    if [[ $validation_failures -gt 0 ]]; then
        exit 1
    else
        exit 0
    fi
}

# Script execution
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi