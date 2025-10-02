# GIS Data Platform Development Makefile
# Consolidates common development tasks for easier onboarding

.PHONY: help up down logs clean db-setup db-logs db-test migrate shell superuser lint test build

# Default target
help:
	@echo "GIS Data Platform Development Commands"
	@echo "======================================"
	@echo ""
	@echo "Core Services:"
	@echo "  make up          - Start all services"
	@echo "  make down        - Stop all services"
	@echo "  make clean       - ⚠️  Stop services and remove volumes (DESTRUCTIVE)"
	@echo "  make clean-unsafe - Stop services and remove volumes WITHOUT confirmation"
	@echo ""
	@echo "Database Management:"
	@echo "  make db-setup    - Setup databases (no migrations)"
	@echo "  make db-setup-migrate - Setup databases with migrations"
	@echo "  make db-force    - ⚠️  Force rebuild databases (DESTROYS ALL DATA)"
	@echo "  make db-force-unsafe - Force rebuild WITHOUT confirmation (CI/CD only)"
	@echo "  make db-test     - Test database connections"
	@echo "  make db-logs DB={platform|users|billing} - View database logs"
	@echo ""
	@echo "Development:"
	@echo "  make migrate     - Run Django migrations for all databases"
	@echo "  make migrate-single - Run Django migrations (single database mode)"
	@echo "  make shell       - Django shell"
	@echo "  make superuser   - Create Django superuser"
	@echo ""
	@echo "Service Logs:"
	@echo "  make logs SERVICE={api|frontend|db_platform|db_users|db_billing} - View service logs"
	@echo "  make logs        - View all service logs"
	@echo ""
	@echo "Maintenance:"
	@echo "  make lint        - Run code linting"
	@echo "  make test        - Run tests"
	@echo "  make build       - Rebuild containers"
	@echo ""
	@echo "Safety & Backup:"
	@echo "  make backup-reminder    - Show backup recommendations"
	@echo "  make show-data-status   - Show current database sizes and status"
	@echo "  make dry-run-clean      - Preview what 'clean' would remove"
	@echo "  make dry-run-db-force   - Preview what 'db-force' would destroy"
	@echo ""
	@echo "⚠️  WARNING: Commands marked with ⚠️  are DESTRUCTIVE and will require confirmation."
	@echo "    Use '-unsafe' variants only in CI/CD environments."
	@echo "    All data affected by destructive operations will be PERMANENTLY LOST."
	@echo "    Run 'make backup-reminder' before destructive operations."

# Service management
up:
	@echo "Starting all services..."
	docker-compose up -d

down:
	@echo "Stopping all services..."
	docker-compose down

clean:
	@echo "⚠️  WARNING: This will STOP all services and REMOVE all volumes!"
	@echo "⚠️  ALL database data, logs, and cached data will be PERMANENTLY LOST!"
	@./scripts/confirm-action.sh "stop services and remove ALL volumes including database data" || exit 1
	@echo "Proceeding with volume removal..."
	docker-compose down -v
	@echo "✅ All services stopped and volumes removed"

clean-unsafe:
	@echo "⚠️  DANGER: Removing all volumes WITHOUT confirmation!"
	@echo "This should only be used in CI/CD environments."
	docker-compose down -v

# Database management
db-setup:
	@echo "Setting up databases without migrations..."
	./scripts/setup_databases.sh --verbose

db-setup-migrate:
	@echo "Setting up databases with migrations..."
	./scripts/setup_databases.sh --verbose --run-migrations

db-force:
	@echo "⚠️  WARNING: This will DESTROY all database data!"
	@echo "⚠️  Platform, Users, and Billing databases will be completely wiped!"
	@echo "⚠️  All datasets, user profiles, and billing records will be PERMANENTLY LOST!"
	@./scripts/confirm-action.sh "destroy ALL database data (Platform, Users, Billing)" || exit 1
	@echo "Proceeding with database rebuild..."
	./scripts/setup_databases.sh --verbose --force
	@echo "✅ Database rebuild completed"

db-force-unsafe:
	@echo "⚠️  DANGER: Destroying all database data WITHOUT confirmation!"
	@echo "This should only be used in CI/CD environments."
	SKIP_CONFIRMATION=true ./scripts/setup_databases.sh --verbose --force

db-test:
	@echo "Testing database connections..."
	./scripts/test_db_connections.sh --verbose

db-logs:
ifdef DB
	@echo "Viewing logs for $(DB) database..."
	docker-compose logs -f db_$(DB)
else
	@echo "Usage: make db-logs DB=platform|users|billing"
	@echo "Example: make db-logs DB=platform"
endif

# Development commands
migrate:
	@echo "Running Django migrations for all databases..."
	docker-compose exec api python manage.py migrate --database=default
	docker-compose exec api python manage.py migrate --database=users
	docker-compose exec api python manage.py migrate --database=billing

migrate-single:
	@echo "Running Django migrations (single database mode)..."
	docker-compose exec api python manage.py migrate

shell:
	@echo "Starting Django shell..."
	docker-compose exec api python manage.py shell

superuser:
	@echo "Creating Django superuser..."
	docker-compose exec api python manage.py createsuperuser

# Service logs
logs:
ifdef SERVICE
	@echo "Viewing logs for $(SERVICE)..."
	docker-compose logs -f $(SERVICE)
else
	@echo "Viewing logs for all services..."
	docker-compose logs -f
endif

# Maintenance tasks
lint:
	@echo "Running code linting..."
	@if [ -f "pyproject.toml" ] || [ -f "setup.cfg" ]; then \
		docker-compose exec api python -m flake8 . || echo "flake8 not configured"; \
		docker-compose exec api python -m black --check . || echo "black not configured"; \
		docker-compose exec api python -m isort --check-only . || echo "isort not configured"; \
	else \
		echo "No linting configuration found"; \
	fi

test:
	@echo "Running tests..."
	docker-compose exec api python manage.py test

build:
	@echo "Rebuilding containers..."
	docker-compose build

# Database readiness check (internal helper)
wait-for-db:
	@echo "Waiting for databases to be ready..."
	./scripts/wait-for-db.sh

# Quick status check
status:
	@echo "Service status:"
	@docker-compose ps
	@echo ""
	@echo "Database connection status:"
	@./scripts/test_db_connections.sh || echo "Some databases may not be ready"

# Safety and backup helpers
backup-reminder:
	@echo "⚠️  BACKUP REMINDER:"
	@echo "Before running destructive operations, consider backing up:"
	@echo "  • Database dumps: docker-compose exec db_platform pg_dump -U postgres gis_platform > backup.sql"
	@echo "  • Volume snapshots: docker volume inspect gis_data_platform_platform_db_data"
	@echo "  • Configuration files: cp .env.development .env.backup"
	@echo ""

dry-run-clean:
	@echo "DRY RUN: What 'make clean' would remove:"
	@echo "Services that would be stopped:"
	@docker-compose ps --services
	@echo ""
	@echo "Volumes that would be removed:"
	@docker volume ls -q | grep -E "(platform|users|billing)" || echo "No matching volumes found"
	@echo ""
	@echo "To actually perform this operation, run: make clean"

dry-run-db-force:
	@echo "DRY RUN: What 'make db-force' would destroy:"
	@echo "Database containers that would be recreated:"
	@docker-compose ps db_platform db_users db_billing 2>/dev/null || echo "Database containers not running"
	@echo ""
	@echo "Volumes that would be destroyed:"
	@docker volume ls -q | grep -E "(platform_db_data|users_db_data|billing_db_data)" || echo "No database volumes found"
	@echo ""
	@echo "To actually perform this operation, run: make db-force"

# Show current data status before destructive operations
show-data-status:
	@echo "Current Data Status:"
	@echo "==================="
	@echo "Database containers:"
	@docker-compose ps db_platform db_users db_billing || echo "No database containers running"
	@echo ""
	@echo "Database volumes:"
	@docker volume ls | grep -E "(platform|users|billing)" || echo "No database volumes found"
	@echo ""
	@echo "Approximate data sizes:"
	@docker-compose exec db_platform psql -U postgres -d gis_platform -c "SELECT pg_size_pretty(pg_database_size('gis_platform')) AS platform_size;" 2>/dev/null || echo "Platform DB not accessible"
	@docker-compose exec db_users psql -U postgres -d gis_users -c "SELECT pg_size_pretty(pg_database_size('gis_users')) AS users_size;" 2>/dev/null || echo "Users DB not accessible"
	@docker-compose exec db_billing psql -U postgres -d gis_billing -c "SELECT pg_size_pretty(pg_database_size('gis_billing')) AS billing_size;" 2>/dev/null || echo "Billing DB not accessible"