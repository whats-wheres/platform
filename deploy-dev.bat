@echo off
REM Development Deployment Script (Windows)
REM This script deploys the application in development mode with exposed ports

echo Starting development deployment...

REM Set environment variables
set COMPOSE_FILE=docker-compose.yml;docker-compose.dev.yml

REM Ensure we have the required .env file
if not exist ".env" (
    echo Warning: .env file not found. Copying from .env.example
    if exist ".env.example" (
        copy ".env.example" ".env"
        echo Please review and update .env with your specific configuration
    ) else (
        echo Error: Neither .env nor .env.example found
        exit /b 1
    )
)

echo Building and starting services...
docker-compose up -d --build

echo Waiting for services to be ready...
timeout /t 30 /nobreak > nul

echo Running database migrations...
docker-compose exec -T api python manage.py migrate --database=default
docker-compose exec -T api python manage.py migrate --database=users
docker-compose exec -T api python manage.py migrate --database=billing

echo Collecting static files...
docker-compose exec -T api python manage.py collectstatic --noinput

echo Development deployment complete!
echo.
echo Services are accessible at:
echo   Frontend: http://localhost:3000
echo   API: http://localhost:8000
echo   Database (Platform): localhost:5432
echo   Database (Users): localhost:5433
echo   Database (Billing): localhost:5434
echo   Redis: localhost:6379
echo   Nginx: http://localhost:80
echo.
echo To view logs: docker-compose logs -f
echo To stop services: docker-compose down