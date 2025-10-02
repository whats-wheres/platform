@echo off
REM Production Deployment Script (Windows)
REM This script deploys the application in production mode

echo Starting production deployment...

REM Set environment variables
set COMPOSE_FILE=docker-compose.yml;docker-compose.prod.yml

REM Ensure we have the required .env file
if not exist ".env" (
    echo Error: .env file not found for production deployment
    echo Please create .env based on .env.production.example with secure values
    exit /b 1
)

REM Check for production environment variables
echo Validating production environment...
findstr /C:"your-secure" .env >nul
if %errorlevel% equ 0 (
    echo Warning: Found placeholder values in .env file
    echo Please ensure all placeholder values are replaced with secure production values
    set /p "continue=Continue anyway? (y/N): "
    if /i not "%continue%"=="y" exit /b 1
)

echo Pulling latest images...
docker-compose pull

echo Building and starting services...
docker-compose up -d --build

echo Waiting for services to be ready...
timeout /t 60 /nobreak > nul

echo Running database migrations...
docker-compose exec -T api python manage.py migrate --database=default
docker-compose exec -T api python manage.py migrate --database=users
docker-compose exec -T api python manage.py migrate --database=billing

echo Collecting static files...
docker-compose exec -T api python manage.py collectstatic --noinput

echo Running health checks...
docker-compose ps

echo Production deployment complete!
echo.
echo Services are running with the following access:
echo   Frontend: https://www.whats-where.com
echo   API: https://api.whats-where.com
echo   Admin: https://api.whats-where.com/admin/
echo.
echo To view logs: docker-compose logs -f
echo To check service status: docker-compose ps
echo To stop services: docker-compose down