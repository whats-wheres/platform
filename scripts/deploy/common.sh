#!/bin/bash

# Common Deployment Helper Functions
# Centralised utilities for deployment scripts to avoid code drift
# Usage: source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

# Ensure this script is sourced, not executed
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    echo "Error: common.sh should be sourced, not executed directly"
    echo "Usage: source \"\$(dirname \"\${BASH_SOURCE[0]}\")/common.sh\""
    exit 1
fi

# Colours for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
NC='\033[0m' # No Colour

# Source the tools wrapper
COMMON_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$COMMON_DIR/tools.sh" ]]; then
    source "$COMMON_DIR/tools.sh"
else
    echo -e "${RED}Warning: tools.sh not found - deployment tools may not work properly${NC}" >&2
fi

# Docker Compose command detection
detect_compose_command() {
    if command -v docker &> /dev/null && docker compose version &> /dev/null; then
        echo "docker compose"
    elif command -v docker-compose &> /dev/null; then
        echo "docker-compose"
    else
        echo ""
    fi
}

# Set global compose command - call this in each script
setup_compose_command() {
    COMPOSE_CMD=$(detect_compose_command)
    if [[ -z "$COMPOSE_CMD" ]]; then
        echo -e "${RED}Error: Neither 'docker compose' nor 'docker-compose' is available${NC}" >&2
        return 1
    fi
    export COMPOSE_CMD
    return 0
}

# Database configuration setup
setup_database_config() {
    export DB_NAME="${DB_NAME:-gis_data_platform}"
    export DB_USER="${DB_USER:-postgres}"
    export DB_HOST="${DB_HOST:-localhost}"
    export DB_PORT="${DB_PORT:-5432}"
    export DATABASE_URL="${DATABASE_URL:-postgresql://$DB_USER@$DB_HOST:$DB_PORT/$DB_NAME}"
}

# API configuration setup  
setup_api_config() {
    export API_BASE_URL="${API_BASE_URL:-http://localhost:8000}"
}

# Check if required command is available
require_cmd() { 
    local cmd="$1"
    if ! command -v "$cmd" >/dev/null 2>&1; then 
        echo -e "${RED}Missing required command: $cmd${NC}" >&2
        return 1
    fi
    return 0
}

# Preflight checks for common tools
# Enhanced preflight checks with fallback support
preflight_checks() {
    echo -e "${BLUE}Running deployment preflight checks...${NC}"
    
    local critical_failures=0
    local warnings=0
    
    # Check Docker (always required)
    if ! command -v docker >/dev/null 2>&1; then
        echo -e "${RED}✗ Docker is not available${NC}" >&2
        ((critical_failures++))
    elif ! timeout 10 docker info >/dev/null 2>&1; then
        echo -e "${RED}✗ Docker daemon is not running or not responding${NC}" >&2
        ((critical_failures++))
    else
        echo -e "${GREEN}✓ Docker is available${NC}"
    fi
    
    # Check Docker Compose
    if ! setup_compose_command; then
        echo -e "${RED}✗ Docker Compose is not available${NC}" >&2
        ((critical_failures++))
    else
        echo -e "${GREEN}✓ Docker Compose available ($COMPOSE_CMD)${NC}"
    fi
    
    # Check deployment tools with fallbacks
    if command -v get_tool_method >/dev/null 2>&1; then
        local jq_method
        jq_method=$(get_tool_method "jq" 2>/dev/null || echo "unavailable")
        case "$jq_method" in
            "system"|"docker"|"portable")
                echo -e "${GREEN}✓ jq available via $jq_method${NC}"
                ;;
            "unavailable")
                echo -e "${YELLOW}⚠ jq not found - will attempt to download portable version${NC}"
                ((warnings++))
                ;;
        esac
        
        local psql_method
        psql_method=$(get_tool_method "psql" 2>/dev/null || echo "unavailable")
        case "$psql_method" in
            "system"|"docker")
                echo -e "${GREEN}✓ psql available via $psql_method${NC}"
                ;;
            "unavailable")
                echo -e "${YELLOW}⚠ psql will use Docker container${NC}"
                ((warnings++))
                ;;
        esac
    else
        echo -e "${YELLOW}⚠ Tools wrapper not loaded - using fallback checks${NC}"
        ((warnings++))
        
        # Fallback checks
        if command -v jq >/dev/null 2>&1; then
            echo -e "${GREEN}✓ jq available (system)${NC}"
        else
            echo -e "${YELLOW}⚠ jq not available (system)${NC}"
            ((warnings++))
        fi
        
        if command -v psql >/dev/null 2>&1; then
            echo -e "${GREEN}✓ psql available (system)${NC}"
        else
            echo -e "${YELLOW}⚠ psql not available (will use Docker)${NC}"
            ((warnings++))
        fi
    fi
    
    # Check curl (commonly available)
    if command -v curl >/dev/null 2>&1; then
        echo -e "${GREEN}✓ curl is available${NC}"
    else
        echo -e "${YELLOW}⚠ curl is not available - API tests may fail${NC}"
        ((warnings++))
    fi
    
    # Summary
    echo
    if [[ $critical_failures -gt 0 ]]; then
        echo -e "${RED}✗ Preflight checks failed with $critical_failures critical issue(s)${NC}" >&2
        return 1
    elif [[ $warnings -gt 0 ]]; then
        echo -e "${YELLOW}⚠ Preflight checks passed with $warnings warning(s)${NC}"
        echo -e "${BLUE}Deployment will proceed with fallback methods${NC}"
    else
        echo -e "${GREEN}✓ All preflight checks passed${NC}"
    fi
    
    return 0
}

# Safe JSON append helper function using containerized tools
append_json_array() {
    local file="$1"
    local array_key="$2" 
    local obj="$3"
    
    if [[ ! -f "$file" ]]; then
        echo "{\"$array_key\": []}" > "$file"
    fi
    
    # Try to use containerized jq
    if command -v exec_jq >/dev/null 2>&1; then
        local tmp=$(mktemp)
        # Validate and clean the JSON object
        if echo "$obj" | exec_jq -c . > "$tmp" 2>/dev/null; then
            # Use --slurpfile to safely read the object
            exec_jq --slurpfile entry "$tmp" ".$array_key += \$entry" "$file" > "$tmp.out" && mv "$tmp.out" "$file"
        else
            # Fallback: create simple JSON object from parameters
            echo "{}" > "$tmp"
        fi
        rm -f "$tmp" "$tmp.out" 2>/dev/null
    elif command -v jq >/dev/null 2>&1; then
        local tmp=$(mktemp)
        # Validate and clean the JSON object
        if echo "$obj" | jq -c . > "$tmp" 2>/dev/null; then
            # Use --slurpfile to safely read the object
            jq --slurpfile entry "$tmp" ".$array_key += \$entry" "$file" > "$tmp.out" && mv "$tmp.out" "$file"
        else
            # Fallback: create simple JSON object from parameters
            echo "{}" > "$tmp"
        fi
        rm -f "$tmp" "$tmp.out" 2>/dev/null
    else
        # Fallback: write line-delimited JSON entries
        echo "$obj" >> "${file%.json}.ndjson"
    fi
}

# Build JSON object safely using containerized jq
build_json_object() {
    # Try containerized jq first
    if command -v exec_jq >/dev/null 2>&1; then
        # Use jq with --arg for string safety
        exec_jq -n \
           --arg operation "$1" \
           --arg status "$2" \
           --arg message "$3" \
           --arg details "${4:-}" \
           --arg duration "${5:-0}" \
           --arg timestamp "$(date -Iseconds)" \
           '{
               operation: $operation,
               status: $status, 
               message: $message,
               details: $details,
               duration_seconds: ($duration | tonumber),
               timestamp: $timestamp
           }'
    elif command -v jq >/dev/null 2>&1; then
        # Use jq with --arg for string safety
        jq -n \
           --arg operation "$1" \
           --arg status "$2" \
           --arg message "$3" \
           --arg details "${4:-}" \
           --arg duration "${5:-0}" \
           --arg timestamp "$(date -Iseconds)" \
           '{
               operation: $operation,
               status: $status, 
               message: $message,
               details: $details,
               duration_seconds: ($duration | tonumber),
               timestamp: $timestamp
           }'
    else
        # Fallback: simple JSON construction
        cat << EOF
{
    "operation": "$1",
    "status": "$2", 
    "message": "$3",
    "details": "${4:-}",
    "duration_seconds": ${5:-0},
    "timestamp": "$(date -Iseconds)"
}
EOF
    fi
}

# Standard phase result structure
create_phase_result() {
    local phase="$1"
    local operations_key="${2:-operations}"
    local file="$3"
    
    if command -v jq >/dev/null 2>&1; then
        jq -n \
           --arg phase "$phase" \
           --arg start_time "$(date -Iseconds)" \
           --arg operations_key "$operations_key" \
           '{
               phase: $phase,
               start_time: $start_time,
               ($operations_key): [],
               summary: {
                   total_operations: 0,
                   successes: 0,
                   failures: 0,
                   success_rate: 0,
                   end_time: null,
                   duration_seconds: 0
               }
           }' > "$file"
    else
        cat > "$file" << EOF
{
    "phase": "$phase",
    "start_time": "$(date -Iseconds)",
    "$operations_key": [],
    "summary": {
        "total_operations": 0,
        "successes": 0,
        "failures": 0,
        "success_rate": 0,
        "end_time": null,
        "duration_seconds": 0
    }
}
EOF
    fi
}

# Update phase summary statistics
update_phase_summary() {
    local file="$1"
    local total="$2"
    local successes="$3"
    local failures="$4"
    local duration="$5"
    
    # Try containerized jq first
    if command -v exec_jq >/dev/null 2>&1; then
        local success_rate=0
        if [[ $total -gt 0 ]]; then
            success_rate=$(( (successes * 100) / total ))
        fi
        
        local tmp=$(mktemp)
        exec_jq --arg total "$total" \
           --arg successes "$successes" \
           --arg failures "$failures" \
           --arg success_rate "$success_rate" \
           --arg duration "$duration" \
           --arg end_time "$(date -Iseconds)" \
           '.summary = {
               total_operations: ($total | tonumber),
               successes: ($successes | tonumber), 
               failures: ($failures | tonumber),
               success_rate: ($success_rate | tonumber),
               end_time: $end_time,
               duration_seconds: ($duration | tonumber)
           }' "$file" > "$tmp" && mv "$tmp" "$file"
    elif command -v jq >/dev/null 2>&1; then
        local success_rate=0
        if [[ $total -gt 0 ]]; then
            success_rate=$(( (successes * 100) / total ))
        fi
        
        local tmp=$(mktemp)
        jq --arg total "$total" \
           --arg successes "$successes" \
           --arg failures "$failures" \
           --arg success_rate "$success_rate" \
           --arg duration "$duration" \
           --arg end_time "$(date -Iseconds)" \
           '.summary = {
               total_operations: ($total | tonumber),
               successes: ($successes | tonumber), 
               failures: ($failures | tonumber),
               success_rate: ($success_rate | tonumber),
               end_time: $end_time,
               duration_seconds: ($duration | tonumber)
           }' "$file" > "$tmp" && mv "$tmp" "$file"
    fi
}

# Validate API endpoint availability
validate_api_endpoint() {
    local endpoint="$1"
    local timeout="${2:-10}"
    
    if ! require_cmd curl; then
        echo -e "${YELLOW}curl not available, skipping API validation${NC}"
        return 0
    fi
    
    local full_url="${API_BASE_URL}${endpoint}"
    
    if curl -s -f --max-time "$timeout" "$full_url" >/dev/null 2>&1; then
        echo -e "${GREEN}✓ API endpoint accessible: $endpoint${NC}"
        return 0
    else
        echo -e "${RED}✗ API endpoint failed: $endpoint${NC}" >&2
        return 1
    fi
}

# Docker compose wrapper with consistent project file
compose_exec() {
    $COMPOSE_CMD -f "$PROJECT_ROOT/docker-compose.yml" "$@"
}

# Detect database service name
detect_db_service() {
    local compose_cmd="${COMPOSE_CMD:-docker-compose}"
    
    # Try different common database service names
    local db_services=("db" "db_platform" "postgres" "database")
    
    for service in "${db_services[@]}"; do
        if $compose_cmd ps --services 2>/dev/null | grep -q "^${service}$"; then
            echo "$service"
            return 0
        fi
    done
    
    # Fallback to first available service with postgres in the name
    local postgres_service
    postgres_service=$($compose_cmd ps --services 2>/dev/null | grep -i postgres | head -1)
    
    if [[ -n "$postgres_service" ]]; then
        echo "$postgres_service"
        return 0
    fi
    
    # Default fallback
    echo "db"
    return 1
}

# Database command wrapper with automatic service detection
db_exec() {
    local db_service
    db_service=$(detect_db_service 2>/dev/null || echo "db")
    
    compose_exec exec -T "$db_service" psql -U "$DB_USER" -d "$DB_NAME" "$@"
}

# API command wrapper  
api_exec() {
    compose_exec exec -T api "$@"
}

# Common logging function
log_common() {
    local level="$1"
    local message="$2"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    
    case "$level" in
        "INFO")  echo -e "${timestamp} ${BLUE}[INFO]${NC}  $message" ;;
        "WARN")  echo -e "${timestamp} ${YELLOW}[WARN]${NC}  $message" ;;
        "ERROR") echo -e "${timestamp} ${RED}[ERROR]${NC} $message" ;;
        "SUCCESS") echo -e "${timestamp} ${GREEN}[SUCCESS]${NC} $message" ;;
        *) echo -e "${timestamp} [$level] $message" ;;
    esac
}

# Export functions and variables that should be available globally
export -f detect_compose_command setup_compose_command setup_database_config setup_api_config
export -f require_cmd preflight_checks append_json_array build_json_object 
export -f create_phase_result update_phase_summary validate_api_endpoint
export -f compose_exec db_exec api_exec log_common

# Auto-setup when sourced (can be disabled with SKIP_AUTO_SETUP=1)
if [[ -z "${SKIP_AUTO_SETUP:-}" ]]; then
    setup_database_config
    setup_api_config
fi

echo -e "${GREEN}✓ Common deployment functions loaded${NC}"