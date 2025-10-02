#!/bin/bash

# Deployment Tools Wrapper
# Provides containerized and portable versions of deployment dependencies
# Ensures zero-dependency deployment across all platforms

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Tool availability cache
declare -A TOOL_CACHE

# Detect Docker Compose command
detect_compose_command() {
    if [[ -n "${COMPOSE_CMD:-}" ]]; then
        echo "$COMPOSE_CMD"
        return
    fi
    
    if command -v docker-compose >/dev/null 2>&1; then
        echo "docker-compose"
    elif docker compose version >/dev/null 2>&1; then
        echo "docker compose"
    else
        echo "docker-compose" # fallback
    fi
}

# Platform detection
detect_platform() {
    local platform
    case "$(uname -s)" in
        Linux*)     platform="linux";;
        Darwin*)    platform="macos";;
        CYGWIN*)    platform="windows";;
        MINGW*)     platform="windows";;
        MSYS*)      platform="windows";;
        *)          platform="unknown";;
    esac
    echo "$platform"
}

# Check if tool is available and cache result
check_tool_availability() {
    local tool=$1
    local method=$2
    
    local cache_key="${tool}_${method}"
    if [[ -n "${TOOL_CACHE[$cache_key]:-}" ]]; then
        echo "${TOOL_CACHE[$cache_key]}"
        return
    fi
    
    local available="false"
    
    case "$method" in
        "system")
            if command -v "$tool" >/dev/null 2>&1; then
                available="true"
            fi
            ;;
        "docker")
            if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
                available="true"
            fi
            ;;
        "portable")
            case "$tool" in
                "jq")
                    if [[ -f "$PROJECT_ROOT/jq.exe" ]] || [[ -f "$PROJECT_ROOT/jq" ]]; then
                        available="true"
                    fi
                    ;;
            esac
            ;;
    esac
    
    TOOL_CACHE[$cache_key]=$available
    echo "$available"
}

# Get the best available method for a tool
get_tool_method() {
    local tool=$1
    
    # Try methods in order of preference
    if [[ "$(check_tool_availability "$tool" "system")" == "true" ]]; then
        echo "system"
    elif [[ "$(check_tool_availability "$tool" "docker")" == "true" ]]; then
        echo "docker"
    elif [[ "$(check_tool_availability "$tool" "portable")" == "true" ]]; then
        echo "portable"
    else
        echo "unavailable"
    fi
}

# Download portable binary if needed
download_portable_binary() {
    local tool=$1
    local platform=$2
    
    case "$tool" in
        "jq")
            if [[ ! -f "$PROJECT_ROOT/jq" ]] && [[ ! -f "$PROJECT_ROOT/jq.exe" ]]; then
                echo -e "${BLUE}Downloading portable jq binary...${NC}"
                
                case "$platform" in
                    "windows")
                        if [[ ! -f "$PROJECT_ROOT/jq.exe" ]]; then
                            curl -sL "https://github.com/jqlang/jq/releases/download/jq-1.7.1/jq-windows-amd64.exe" \
                                -o "$PROJECT_ROOT/jq.exe" || return 1
                        fi
                        ;;
                    "linux")
                        if [[ ! -f "$PROJECT_ROOT/jq" ]]; then
                            curl -sL "https://github.com/jqlang/jq/releases/download/jq-1.7.1/jq-linux-amd64" \
                                -o "$PROJECT_ROOT/jq" || return 1
                            chmod +x "$PROJECT_ROOT/jq"
                        fi
                        ;;
                    "macos")
                        if [[ ! -f "$PROJECT_ROOT/jq" ]]; then
                            curl -sL "https://github.com/jqlang/jq/releases/download/jq-1.7.1/jq-macos-amd64" \
                                -o "$PROJECT_ROOT/jq" || return 1
                            chmod +x "$PROJECT_ROOT/jq"
                        fi
                        ;;
                esac
                echo -e "${GREEN}Portable jq binary downloaded${NC}"
            fi
            ;;
    esac
}

# Execute jq with best available method
exec_jq() {
    local method
    method=$(get_tool_method "jq")
    
    case "$method" in
        "system")
            jq "$@"
            ;;
        "docker")
            local compose_cmd
            compose_cmd=$(detect_compose_command)
            
            # Try to use existing container first
            if $compose_cmd ps --services --filter status=running | grep -q "api"; then
                $compose_cmd exec -T api jq "$@"
            else
                # Use standalone jq container
                docker run --rm -i stedolan/jq:latest "$@"
            fi
            ;;
        "portable")
            local platform
            platform=$(detect_platform)
            
            download_portable_binary "jq" "$platform"
            
            case "$platform" in
                "windows")
                    "$PROJECT_ROOT/jq.exe" "$@"
                    ;;
                *)
                    "$PROJECT_ROOT/jq" "$@"
                    ;;
            esac
            ;;
        "unavailable")
            echo -e "${RED}Error: jq is not available and cannot be installed${NC}" >&2
            echo -e "${YELLOW}Please install jq or ensure Docker is running${NC}" >&2
            return 1
            ;;
    esac
}

# Execute psql with best available method
exec_psql() {
    local method
    method=$(get_tool_method "psql")
    
    case "$method" in
        "system")
            psql "$@"
            ;;
        "docker")
            local compose_cmd
            compose_cmd=$(detect_compose_command)
            
            # Use database container
            if $compose_cmd ps --services --filter status=running | grep -q "db"; then
                $compose_cmd exec -T db psql "$@"
            else
                echo -e "${RED}Error: Database container is not running${NC}" >&2
                return 1
            fi
            ;;
        "unavailable")
            echo -e "${RED}Error: psql is not available${NC}" >&2
            echo -e "${YELLOW}Please install PostgreSQL client or ensure Docker is running${NC}" >&2
            return 1
            ;;
    esac
}

# Database operation wrapper that uses Docker container
db_exec() {
    local compose_cmd
    compose_cmd=$(detect_compose_command)
    
    # Always prefer Docker container for database operations
    if $compose_cmd ps --services --filter status=running | grep -q "db" 2>/dev/null; then
        $compose_cmd exec -T db "$@"
    else
        echo -e "${RED}Error: Database container is not running${NC}" >&2
        echo -e "${YELLOW}Please start Docker services first${NC}" >&2
        return 1
    fi
}

# Health check for all tools
health_check() {
    echo -e "${BLUE}Deployment Tools Health Check${NC}"
    echo "==============================="
    
    local platform
    platform=$(detect_platform)
    echo "Platform: $platform"
    echo
    
    # Check Docker
    local docker_status="❌"
    if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
        docker_status="✅"
    fi
    echo -e "Docker: $docker_status"
    
    # Check Docker Compose
    local compose_cmd
    compose_cmd=$(detect_compose_command)
    local compose_status="❌"
    if $compose_cmd version >/dev/null 2>&1; then
        compose_status="✅"
    fi
    echo -e "Docker Compose ($compose_cmd): $compose_status"
    
    # Check jq
    local jq_method
    jq_method=$(get_tool_method "jq")
    local jq_status="❌"
    case "$jq_method" in
        "system"|"docker"|"portable") jq_status="✅ ($jq_method)" ;;
        "unavailable") jq_status="❌ (unavailable)" ;;
    esac
    echo -e "jq: $jq_status"
    
    # Check psql
    local psql_method
    psql_method=$(get_tool_method "psql")
    local psql_status="❌"
    case "$psql_method" in
        "system"|"docker") psql_status="✅ ($psql_method)" ;;
        "unavailable") psql_status="❌ (unavailable)" ;;
    esac
    echo -e "psql: $psql_status"
    
    echo
    if [[ "$jq_method" != "unavailable" ]] && [[ "$psql_method" != "unavailable" ]]; then
        echo -e "${GREEN}✅ All tools are available - deployment can proceed${NC}"
        return 0
    else
        echo -e "${YELLOW}⚠ Some tools are missing - deployment may fail${NC}"
        return 1
    fi
}

# Main command dispatcher
main() {
    case "${1:-help}" in
        "jq")
            shift
            exec_jq "$@"
            ;;
        "psql")
            shift
            exec_psql "$@"
            ;;
        "db-exec")
            shift
            db_exec "$@"
            ;;
        "health-check"|"health")
            health_check
            ;;
        "detect-compose")
            detect_compose_command
            ;;
        "help"|"--help"|"-h")
            echo "Deployment Tools Wrapper"
            echo "Usage: $0 <command> [args...]"
            echo
            echo "Commands:"
            echo "  jq [args]        - Execute jq with best available method"
            echo "  psql [args]      - Execute psql with best available method"
            echo "  db-exec [args]   - Execute command in database container"
            echo "  health-check     - Check availability of all tools"
            echo "  detect-compose   - Detect Docker Compose command"
            echo "  help             - Show this help message"
            ;;
        *)
            echo "Unknown command: $1" >&2
            echo "Use '$0 help' for usage information" >&2
            exit 1
            ;;
    esac
}

# Export functions for sourcing
export -f detect_compose_command check_tool_availability get_tool_method
export -f exec_jq exec_psql db_exec health_check

# Execute main if script is run directly
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi