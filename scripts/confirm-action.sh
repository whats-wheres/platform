#!/bin/bash
# Interactive confirmation helper for destructive operations
# Prevents accidental data loss by requiring explicit user confirmation

set -e

# Default configuration
DEFAULT_TIMEOUT=30
CONFIRMATION_PHRASE="yes, destroy data"

# Configuration from environment or defaults
TIMEOUT=${CONFIRM_TIMEOUT:-$DEFAULT_TIMEOUT}
CUSTOM_PHRASE=${CONFIRM_PHRASE:-$CONFIRMATION_PHRASE}
ACTION_DESCRIPTION="$1"
SKIP_CONFIRMATION=${SKIP_CONFIRMATION:-false}

# Colour codes for enhanced visibility
RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Colour

# Logging functions with colours
log_error() {
    echo -e "${RED}[ERROR] $1${NC}" >&2
}

log_warning() {
    echo -e "${YELLOW}[WARNING] $1${NC}"
}

log_info() {
    echo -e "${BLUE}[INFO] $1${NC}"
}

log_success() {
    echo -e "${GREEN}[SUCCESS] $1${NC}"
}

# Help message
show_help() {
    cat << EOF
Interactive Confirmation Helper for Destructive Operations

USAGE:
    $0 "action description" [OPTIONS]

DESCRIPTION:
    Prevents accidental data loss by requiring explicit user confirmation
    for dangerous operations. Users must type a confirmation phrase exactly.

ARGUMENTS:
    action_description    Description of the destructive action to confirm

OPTIONS:
    --timeout SECONDS     Maximum wait time for user input (default: $DEFAULT_TIMEOUT)
    --phrase "text"       Custom confirmation phrase (default: "$CONFIRMATION_PHRASE")
    --skip-confirmation   Skip confirmation (for CI/CD environments only)
    --help               Show this help message

ENVIRONMENT VARIABLES:
    CONFIRM_TIMEOUT      Override default timeout
    CONFIRM_PHRASE       Override default confirmation phrase  
    SKIP_CONFIRMATION    Skip confirmation if set to 'true'

EXAMPLES:
    $0 "destroy all databases"
    $0 "remove all volumes" --timeout 60
    $0 "delete user data" --phrase "delete everything"
    SKIP_CONFIRMATION=true $0 "automated cleanup"

RETURN CODES:
    0    User confirmed the action
    1    User declined, timeout, or invalid input
    2    Invalid arguments or configuration
EOF
}

# Parse command line arguments
parse_arguments() {
    if [[ $# -eq 0 ]]; then
        log_error "Action description is required"
        echo "Use --help for usage information"
        exit 2
    fi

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
            --phrase)
                if [[ -n $2 ]]; then
                    CUSTOM_PHRASE="$2"
                    shift 2
                else
                    log_error "Confirmation phrase cannot be empty"
                    exit 2
                fi
                ;;
            --skip-confirmation)
                SKIP_CONFIRMATION=true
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
                # First non-option argument is the action description
                if [[ -z "$ACTION_DESCRIPTION" ]]; then
                    ACTION_DESCRIPTION="$1"
                    shift
                else
                    log_error "Multiple action descriptions provided"
                    exit 2
                fi
                ;;
        esac
    done

    if [[ -z "$ACTION_DESCRIPTION" ]]; then
        log_error "Action description is required"
        exit 2
    fi
}

# Check if we're running in a CI/CD environment
is_ci_environment() {
    [[ -n "$CI" || -n "$GITHUB_ACTIONS" || -n "$GITLAB_CI" || -n "$JENKINS_URL" ]]
}

# Display warning and get user confirmation
get_user_confirmation() {
    echo ""
    echo "════════════════════════════════════════════════════════════════"
    log_warning "⚠️  DESTRUCTIVE OPERATION WARNING ⚠️"
    echo "════════════════════════════════════════════════════════════════"
    echo ""
    log_warning "You are about to: ${ACTION_DESCRIPTION}"
    echo ""
    log_error "THIS ACTION CANNOT BE UNDONE!"
    log_error "ALL DATA AFFECTED BY THIS OPERATION WILL BE PERMANENTLY LOST!"
    echo ""
    log_info "If you're not completely sure, press Ctrl+C to cancel now."
    echo ""
    echo "════════════════════════════════════════════════════════════════"
    echo ""
    
    # Show what user needs to type
    log_info "To proceed, type exactly: ${CUSTOM_PHRASE}"
    log_info "Or press Ctrl+C to cancel"
    echo ""
    
    # Set timeout for user input
    if command -v timeout >/dev/null 2>&1; then
        echo -n "Confirmation (timeout in ${TIMEOUT}s): "
        if ! user_input=$(timeout "$TIMEOUT" bash -c 'read -r input; echo "$input"' 2>/dev/null); then
            echo ""
            log_error "Confirmation timeout after ${TIMEOUT} seconds"
            log_info "Operation cancelled for safety"
            return 1
        fi
    else
        # Fallback for systems without timeout command
        echo -n "Confirmation: "
        read -r user_input
    fi
    
    # Check if user input matches exactly
    if [[ "$user_input" == "$CUSTOM_PHRASE" ]]; then
        echo ""
        log_success "Confirmation received. Proceeding with operation..."
        echo ""
        return 0
    else
        echo ""
        log_error "Confirmation failed. You typed: '$user_input'"
        log_error "Expected exactly: '$CUSTOM_PHRASE'"
        log_info "Operation cancelled for safety"
        return 1
    fi
}

# Show operation summary before confirmation
show_operation_summary() {
    echo ""
    log_info "Operation Summary:"
    log_info "  Action: $ACTION_DESCRIPTION"
    log_info "  Timeout: ${TIMEOUT} seconds"
    log_info "  Required phrase: '$CUSTOM_PHRASE'"
    
    if is_ci_environment; then
        log_warning "  CI/CD environment detected"
    fi
    
    if [[ "$SKIP_CONFIRMATION" == "true" ]]; then
        log_warning "  Confirmation will be skipped"
    fi
}

# Main confirmation logic
main() {
    # Parse arguments
    parse_arguments "$@"
    
    # Skip confirmation in CI or when explicitly requested
    if [[ "$SKIP_CONFIRMATION" == "true" ]]; then
        if is_ci_environment; then
            log_info "Skipping confirmation in CI/CD environment"
        else
            log_warning "Skipping confirmation as requested (DANGEROUS!)"
        fi
        log_success "Proceeding without confirmation..."
        return 0
    fi
    
    # Check if we're in an interactive terminal
    if [[ ! -t 0 ]]; then
        log_error "Not running in an interactive terminal"
        log_error "Cannot get user confirmation for destructive operation"
        log_info "Use SKIP_CONFIRMATION=true for automated environments"
        return 1
    fi
    
    # Show summary and get confirmation
    show_operation_summary
    get_user_confirmation
}

# Handle script interruption (Ctrl+C)
trap 'echo ""; log_info "Operation cancelled by user"; exit 1' INT TERM

# Run main function with all arguments
main "$@"