#!/bin/bash
# Django Migration Validation Script for Docker Environment
# Usage: ./scripts/validate_migrations_docker.sh [--verbose] [--check-only]

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
DOCKER_SERVICE="api"
VERBOSE=false
CHECK_ONLY=false

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --verbose|-v)
            VERBOSE=true
            shift
            ;;
        --check-only|-c)
            CHECK_ONLY=true
            shift
            ;;
        *)
            echo "Unknown option $1"
            exit 1
            ;;
    esac
done

echo -e "${BLUE}=== Django Migration Validation (Docker) ===${NC}"
echo ""

# Function to run Django command in container
run_django_cmd() {
    local cmd=$1
    local description=$2
    
    if [ "$VERBOSE" = true ]; then
        echo -e "${BLUE}Running: $description${NC}"
        echo "Command: docker-compose exec $DOCKER_SERVICE python manage.py $cmd"
    fi
    
    docker-compose exec -T $DOCKER_SERVICE python manage.py $cmd
}

# Function to display results
display_result() {
    local status=$1
    local message=$2
    
    if [ $status -eq 0 ]; then
        echo -e "${GREEN}✓ $message${NC}"
    else
        echo -e "${RED}✗ $message${NC}"
    fi
}

# Initialize counters
PASSED=0
FAILED=0
TOTAL=4

echo -e "${YELLOW}Checking migration status...${NC}"
echo ""

# Test 1: Database connectivity
echo -n "Testing database connection... "
if run_django_cmd "check --database default" "database connectivity check" >/dev/null 2>&1; then
    display_result 0 "Database connection successful"
    ((PASSED++))
else
    display_result 1 "Database connection failed"
    ((FAILED++))
fi

# Test 2: Unapplied migrations
echo -n "Checking for unapplied migrations... "
if run_django_cmd "migrate --check" "unapplied migrations check" >/dev/null 2>&1; then
    display_result 0 "All migrations applied"
    ((PASSED++))
else
    display_result 1 "Unapplied migrations detected"
    ((FAILED++))
    if [ "$VERBOSE" = true ]; then
        echo -e "${YELLOW}Running showmigrations to see status:${NC}"
        run_django_cmd "showmigrations" "show migration status"
    fi
fi

# Test 3: Migration consistency
echo -n "Checking migration dependency consistency... "
if run_django_cmd "showmigrations --plan" "migration plan check" >/dev/null 2>&1; then
    display_result 0 "Migration dependencies consistent"
    ((PASSED++))
else
    display_result 1 "Migration consistency issues detected"
    ((FAILED++))
fi

# Test 4: Model-database consistency
echo -n "Checking model-database consistency... "
if run_django_cmd "check" "Django system check" >/dev/null 2>&1; then
    display_result 0 "Models and database are consistent"
    ((PASSED++))
else
    display_result 1 "Model-database inconsistencies found"
    ((FAILED++))
fi

if [ "$CHECK_ONLY" = false ]; then
    echo ""
    echo -e "${BLUE}=== Current Migration Status ===${NC}"
    run_django_cmd "showmigrations" "current migration status"
    
    if [ "$VERBOSE" = true ]; then
        echo ""
        echo -e "${BLUE}=== Detailed Migration Plan ===${NC}"
        run_django_cmd "showmigrations --plan" "detailed migration plan"
    fi
fi

echo ""
echo -e "${BLUE}=== Migration Validation Summary ===${NC}"
echo -e "Tests passed: ${GREEN}$PASSED${NC}/$TOTAL"
echo -e "Tests failed: ${RED}$FAILED${NC}/$TOTAL"

if [ $FAILED -eq 0 ]; then
    echo -e "${GREEN}All migration checks passed! ✓${NC}"
    echo -e "${GREEN}Database is ready for deployment.${NC}"
    exit 0
else
    echo -e "${RED}Migration validation failed! ✗${NC}"
    echo -e "${RED}Review issues above before proceeding with deployment.${NC}"
    echo ""
    echo -e "${YELLOW}Common solutions:${NC}"
    echo "• Run missing migrations: docker-compose exec api python manage.py migrate"
    echo "• Check for merge conflicts in migration files"
    echo "• Verify database connectivity and permissions"
    exit 1
fi