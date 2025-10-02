#!/bin/bash

# Users Database Reference Checker
# This script fails CI if forbidden users database references are found

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "🔍 Checking for forbidden users database references..."

# Directory to scan (exclude node_modules and other irrelevant directories)
SCAN_DIR="${1:-$(pwd)}"
VIOLATIONS_FOUND=0

# Function to report violations
report_violation() {
    local pattern="$1"
    local description="$2"
    
    echo -e "\n${YELLOW}Checking for: $description${NC}"
    
    # Use ripgrep if available, otherwise fall back to grep
    if command -v rg >/dev/null 2>&1; then
        local matches=$(rg --type py --type js --type yml --type yaml --type md \
                        --glob '!**/node_modules/**' \
                        --glob '!**/venv/**' \
                        --glob '!**/__pycache__/**' \
                        --glob '!**/migrations/**' \
                        --glob '!**/backup*/**' \
                        --glob '!scripts/export_users_for_supabase.py' \
                        --glob '!scripts/backup_users_db.sh' \
                        --glob '!scripts/rollback_users_db.sh' \
                        --glob '!scripts/check_users_db_references.sh' \
                        -n "$pattern" "$SCAN_DIR" || true)
    else
        local matches=$(find "$SCAN_DIR" -type f \( -name "*.py" -o -name "*.js" -o -name "*.yml" -o -name "*.yaml" -o -name "*.md" \) \
                        -not -path "*/node_modules/*" \
                        -not -path "*/venv/*" \
                        -not -path "*/__pycache__/*" \
                        -not -path "*/migrations/*" \
                        -not -path "*/backup*/*" \
                        -not -name "export_users_for_supabase.py" \
                        -not -name "backup_users_db.sh" \
                        -not -name "rollback_users_db.sh" \
                        -not -name "check_users_db_references.sh" \
                        -exec grep -Hn "$pattern" {} \; 2>/dev/null || true)
    fi
    
    if [[ -n "$matches" ]]; then
        echo -e "${RED}❌ VIOLATION FOUND:${NC}"
        echo "$matches"
        VIOLATIONS_FOUND=$((VIOLATIONS_FOUND + 1))
    else
        echo -e "${GREEN}✅ No violations found${NC}"
    fi
}

# Check for forbidden patterns
report_violation "\.using\(['\"]users['\"])" "Django ORM .using('users') calls"
report_violation "DATABASES\[['\"]users['\"]" "DATABASES['users'] dictionary access"
report_violation "DatabaseRouter.*users" "Database router references to users database"
report_violation "db_alias.*=.*['\"]users['\"]" "Hardcoded db_alias='users' assignments"

# Summary
echo -e "\n📊 ${YELLOW}Summary:${NC}"
if [[ $VIOLATIONS_FOUND -eq 0 ]]; then
    echo -e "${GREEN}✅ All checks passed! No forbidden users database references found.${NC}"
    exit 0
else
    echo -e "${RED}❌ Found $VIOLATIONS_FOUND violation(s) of users database reference policy.${NC}"
    echo
    echo "Policy: Since the users database has been consolidated into the main platform database,"
    echo "all references to separate 'users' database aliases should be removed."
    echo
    echo "Allowed exceptions:"
    echo "  - Legacy export/backup/rollback scripts (explicitly excluded)"
    echo "  - Migration files (excluded from scanning)"
    echo "  - Documentation describing the migration (when properly contextualized)"
    echo
    echo "To fix violations:"
    echo "  1. Replace .using('users') with .using('default') or remove the .using() clause"
    echo "  2. Remove DATABASES['users'] references from settings"
    echo "  3. Update database routing logic to use default database"
    echo
    exit 1
fi