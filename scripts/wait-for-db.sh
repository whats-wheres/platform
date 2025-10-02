#!/bin/bash
# Database readiness checker using pg_isready
# Replaces fixed sleep delays with proper polling

set -e

# Default configuration
DEFAULT_TIMEOUT=60
DEFAULT_INTERVAL=2
DEFAULT_SERVICES="db_platform db_users db_billing"

# Configuration from environment or defaults
TIMEOUT=${DB_WAIT_TIMEOUT:-$DEFAULT_TIMEOUT}
INTERVAL=${DB_WAIT_INTERVAL:-$DEFAULT_INTERVAL}
SERVICES=${DB_SERVICES:-$DEFAULT_SERVICES}
VERBOSE=${VERBOSE:-false}

# Logging functions
log_info() {
    echo "[INFO] $1"
}

log_verbose() {
    if [ "$VERBOSE" = true ]; then
        echo "[VERBOSE] $1"
    fi
}

log_error() {
    echo "[ERROR] $1" >&2
}

log_success() {
    echo "[SUCCESS] $1"
}

# Help message
show_help() {
    cat << EOF
Database Readiness Checker

USAGE:
    $0 [OPTIONS] [SERVICES...]

DESCRIPTION:
    Waits for PostgreSQL databases to be ready using pg_isready.
    Replaces fixed sleep delays with proper database polling.

OPTIONS:
    --timeout SECONDS     Maximum wait time (default: $DEFAULT_TIMEOUT)
    --interval SECONDS    Check interval (default: $DEFAULT_INTERVAL)
    --verbose             Enable verbose output
    --help               Show this help message

SERVICES:
    Specify which database services to check.
    Default: $DEFAULT_SERVICES

ENVIRONMENT VARIABLES:
    DB_WAIT_TIMEOUT      Override default timeout
    DB_WAIT_INTERVAL     Override default check interval
    DB_SERVICES          Override default services list
    VERBOSE              Enable verbose logging

EXAMPLES:
    $0                                    # Check all default databases
    $0 --verbose db_platform              # Check only platform database
    $0 --timeout 120 db_users db_billing  # Check users and billing with 2min timeout
    VERBOSE=true $0 db_platform           # Environment variable approach

RETURN CODES:
    0    All databases are ready
    1    Timeout or connection failure
    2    Invalid arguments
EOF
}

# Parse command line arguments
parse_arguments() {
    while [[ $# -gt 0 ]]; do
        case $1 in
            --timeout)
                if [[ -n $2 && $2 =~ ^[0-9]+$ ]]; then
                    TIMEOUT="$2"
                    shift 2
                else
                    log_error "Invalid timeout value: $2"
                    exit 2
                fi
                ;;
            --interval)
                if [[ -n $2 && $2 =~ ^[0-9]+$ ]]; then
                    INTERVAL="$2"
                    shift 2
                else
                    log_error "Invalid interval value: $2"
                    exit 2
                fi
                ;;
            --verbose)
                VERBOSE=true
                shift
                ;;
            --help|-h)
                show_help
                exit 0
                ;;
            --*)
                log_error "Unknown option: $1"
                echo "Use --help for usage information"
                exit 2
                ;;
            *)
                # Remaining arguments are service names
                if [[ -z "$*" ]]; then
                    SERVICES=""
                else
                    SERVICES="$*"
                fi
                break
                ;;
        esac
    done
}

# Check if Docker is available and running
check_docker() {
    if ! command -v docker >/dev/null 2>&1; then
        log_error "Docker command not found"
        exit 1
    fi

    if ! docker info >/dev/null 2>&1; then
        log_error "Docker is not running"
        exit 1
    fi

    log_verbose "Docker is available and running"
}

# Check if docker-compose is available
check_docker_compose() {
    if ! command -v docker-compose >/dev/null 2>&1; then
        log_error "docker-compose command not found"
        exit 1
    fi

    log_verbose "docker-compose is available"
}

# Wait for a single database service to be ready
wait_for_service() {
    local service="$1"
    local start_time=$(date +%s)
    local attempts=0
    local max_attempts=$(( TIMEOUT / INTERVAL ))
    
    log_info "Waiting for $service to be ready..."
    log_verbose "Timeout: ${TIMEOUT}s, Interval: ${INTERVAL}s, Max attempts: $max_attempts"
    
    while true; do
        attempts=$((attempts + 1))
        current_time=$(date +%s)
        elapsed=$((current_time - start_time))
        
        # Check if service container exists and is running
        if ! docker-compose ps "$service" >/dev/null 2>&1; then
            log_error "Service $service not found or not defined in docker-compose.yml"
            return 1
        fi
        
        # Check if container is running
        if ! docker-compose ps "$service" | grep -q "Up"; then
            log_verbose "Attempt $attempts/$max_attempts: $service container is not running"
        else
            # Use pg_isready to check database readiness
            if docker-compose exec -T "$service" pg_isready -U postgres >/dev/null 2>&1; then
                log_success "$service is ready (took ${elapsed}s, $attempts attempts)"
                return 0
            else
                log_verbose "Attempt $attempts/$max_attempts: $service database not ready yet"
            fi
        fi
        
        # Check timeout
        if [[ $elapsed -ge $TIMEOUT ]]; then
            log_error "Timeout waiting for $service after ${elapsed}s"
            return 1
        fi
        
        # Check max attempts (additional safety)
        if [[ $attempts -ge $max_attempts ]]; then
            log_error "Max attempts reached for $service ($attempts/$max_attempts)"
            return 1
        fi
        
        sleep "$INTERVAL"
    done
}

# Wait for all specified services
wait_for_all_services() {
    if [[ -z "$SERVICES" ]]; then
        log_info "No services specified, nothing to check"
        return 0
    fi
    
    local failed_services=()
    local total_start_time=$(date +%s)
    
    log_info "Checking database readiness for services: $SERVICES"
    log_verbose "Configuration: timeout=${TIMEOUT}s, interval=${INTERVAL}s"
    
    # Wait for each service
    for service in $SERVICES; do
        if ! wait_for_service "$service"; then
            failed_services+=("$service")
        fi
    done
    
    local total_elapsed=$(( $(date +%s) - total_start_time ))
    
    # Report results
    if [[ ${#failed_services[@]} -eq 0 ]]; then
        log_success "All databases are ready (total time: ${total_elapsed}s)"
        return 0
    else
        log_error "Failed to connect to: ${failed_services[*]}"
        log_error "Total time elapsed: ${total_elapsed}s"
        return 1
    fi
}

# Main function
main() {
    # Parse arguments
    parse_arguments "$@"
    
    # Pre-flight checks
    check_docker
    check_docker_compose
    
    # Wait for databases
    wait_for_all_services
}

# Run main function with all arguments
main "$@"