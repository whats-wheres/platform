#!/bin/bash

# Production Deployment Script
# This script deploys the application in production mode

set -e  # Exit on any error

echo "Starting production deployment..."

# Set environment variables
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml

# Ensure we have the required .env file
if [ ! -f ".env" ]; then
    echo "Error: .env file not found for production deployment"
    echo "Please create .env based on .env.production.example with secure values"
    exit 1
fi

# Check for production environment variables
echo "Validating production environment..."
if grep -q "your-secure" .env; then
    echo "Warning: Found placeholder values in .env file"
    echo "Please ensure all placeholder values are replaced with secure production values"
    read -p "Continue anyway? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Backup existing deployment if it exists
if [ "$(docker-compose ps -q)" ]; then
    echo "Creating backup of current deployment..."
    docker-compose exec -T api python manage.py dumpdata > backup_$(date +%Y%m%d_%H%M%S).json
fi

echo "Pulling latest images..."
docker-compose pull

echo "Building and starting services..."
docker-compose up -d --build

echo "Waiting for services to be ready..."
sleep 60

echo "Running database migrations..."
docker-compose exec -T api python manage.py migrate --database=default
docker-compose exec -T api python manage.py migrate --database=users
docker-compose exec -T api python manage.py migrate --database=billing

echo "Collecting static files..."
docker-compose exec -T api python manage.py collectstatic --noinput

echo "Running health checks..."
docker-compose ps

echo "Production deployment complete!"
echo ""
echo "Services are running with the following access:"
echo "  Frontend: https://www.whats-where.com"
echo "  API: https://api.whats-where.com"
echo "  Admin: https://api.whats-where.com/admin/"
echo ""
echo "To view logs: docker-compose logs -f"
echo "To check service status: docker-compose ps"
echo "To stop services: docker-compose down"