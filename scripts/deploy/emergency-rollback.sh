#!/bin/bash

# Emergency Rollback Wrapper Script
# Purpose: Provides immediate emergency rollback capability
# References: scripts/deploy/rollback-procedures.sh (main rollback implementation)

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
ROLLBACK_SCRIPT="$SCRIPT_DIR/rollback-procedures.sh"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m' # No Color

echo
echo -e "${RED}${BOLD}=================================================${NC}"
echo -e "${RED}${BOLD}        EMERGENCY ROLLBACK INITIATED${NC}"
echo -e "${RED}${BOLD}=================================================${NC}"
echo -e "${RED}⚠  WARNING: This will rollback the database normalisation deployment${NC}"
echo -e "${RED}⚠  This action will restore the system to its previous state${NC}"
echo -e "${RED}⚠  Any data changes since deployment will be lost${NC}"
echo
echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')"
echo "Project Root: $PROJECT_ROOT"
echo "Rollback Script: $ROLLBACK_SCRIPT"
echo

# Check if main rollback script exists
if [[ ! -f "$ROLLBACK_SCRIPT" ]]; then
    echo -e "${RED}✗ ERROR: Main rollback script not found at $ROLLBACK_SCRIPT${NC}"
    echo -e "${YELLOW}Expected rollback script location: scripts/deploy/rollback-procedures.sh${NC}"
    echo
    exit 1
fi

# Check if rollback script is executable
if [[ ! -x "$ROLLBACK_SCRIPT" ]]; then
    echo -e "${YELLOW}⚠ Making rollback script executable...${NC}"
    chmod +x "$ROLLBACK_SCRIPT"
fi

# Emergency confirmation
echo -e "${YELLOW}${BOLD}EMERGENCY ROLLBACK CONFIRMATION${NC}"
echo -e "${YELLOW}This is an emergency rollback procedure.${NC}"
echo

# Get rollback reason
echo -n "Reason for emergency rollback (required): "
read -r ROLLBACK_REASON

if [[ -z "$ROLLBACK_REASON" ]]; then
    echo -e "${RED}✗ Rollback reason is required for emergency procedures${NC}"
    exit 1
fi

echo

# Final confirmation
echo -e "${RED}${BOLD}FINAL CONFIRMATION${NC}"
echo -e "${RED}You are about to execute an emergency rollback${NC}"
echo -e "${RED}Reason: $ROLLBACK_REASON${NC}"
echo

echo -n "Type 'EMERGENCY ROLLBACK' to proceed: "
read -r CONFIRMATION

if [[ "$CONFIRMATION" != "EMERGENCY ROLLBACK" ]]; then
    echo -e "${YELLOW}✗ Emergency rollback cancelled${NC}"
    echo "Emergency rollback was cancelled by user input validation"
    exit 0
fi

echo
echo -e "${BLUE}✓ Emergency rollback confirmed. Initiating rollback procedures...${NC}"
echo

# Log the emergency rollback
EMERGENCY_LOG_DIR="${DEPLOY_LOG_DIR:-$PROJECT_ROOT/logs/deployment}"
mkdir -p "$EMERGENCY_LOG_DIR"
EMERGENCY_LOG="$EMERGENCY_LOG_DIR/emergency-rollback-$(date +%Y%m%d-%H%M%S).log"

{
    echo "Emergency Rollback Log"
    echo "======================"
    echo "Timestamp: $(date -Iseconds)"
    echo "Initiated by: $(whoami)"
    echo "Reason: $ROLLBACK_REASON"
    echo "Project Root: $PROJECT_ROOT"
    echo "Rollback Script: $ROLLBACK_SCRIPT"
    echo
} > "$EMERGENCY_LOG"

echo -e "${BLUE}Emergency rollback logged to: $EMERGENCY_LOG${NC}"

# Execute the main rollback script with emergency parameters
echo -e "${BLUE}Executing rollback procedures...${NC}"
echo

# Export emergency context for rollback script
export EMERGENCY_ROLLBACK=true
export ROLLBACK_REASON="$ROLLBACK_REASON"
export EMERGENCY_LOG="$EMERGENCY_LOG"

# Execute rollback with logging
if "$ROLLBACK_SCRIPT" 2>&1 | tee -a "$EMERGENCY_LOG"; then
    echo
    echo -e "${GREEN}${BOLD}=================================================${NC}"
    echo -e "${GREEN}${BOLD}    EMERGENCY ROLLBACK COMPLETED${NC}"
    echo -e "${GREEN}${BOLD}=================================================${NC}"
    echo -e "${GREEN}✓ Emergency rollback completed successfully${NC}"
    echo -e "${BLUE}➤ System has been restored to previous state${NC}"
    echo -e "${BLUE}➤ Please verify system functionality${NC}"
    echo -e "${YELLOW}➤ Review rollback log for details${NC}"
    echo
    echo "Emergency Log: $EMERGENCY_LOG"
    echo
    exit 0
else
    echo
    echo -e "${RED}${BOLD}=================================================${NC}"
    echo -e "${RED}${BOLD}    EMERGENCY ROLLBACK FAILED${NC}"
    echo -e "${RED}${BOLD}=================================================${NC}"
    echo -e "${RED}✗ Emergency rollback encountered errors${NC}"
    echo -e "${YELLOW}⚠ Manual intervention required${NC}"
    echo -e "${YELLOW}⚠ Contact technical team immediately${NC}"
    echo -e "${YELLOW}⚠ Review emergency log for details${NC}"
    echo
    echo "Emergency Log: $EMERGENCY_LOG"
    echo
    exit 1
fi