#!/bin/bash

# Wait for database to be ready
echo "Waiting for database..."
while ! pg_isready -h $DB_HOST -p ${DB_PORT:-5432} -U $DB_USER; do
    echo "Database is unavailable - sleeping"
    sleep 1
done
echo "Database is up - continuing"

<<<<<<< HEAD
# Run migrations
echo "Running database migrations..."
python manage.py migrate

# Create superuser if it doesn't exist
echo "Creating superuser if it doesn't exist..."
python manage.py shell << EOF
=======
# Check if this is a Celery worker (first argument is 'celery')
if [ "$1" = "celery" ]; then
    echo "Starting Celery worker..."
    exec "$@"
else
    # Run migrations only for API service
    echo "Running database migrations..."
    python manage.py migrate

    # Create superuser if it doesn't exist
    echo "Creating superuser if it doesn't exist..."
    python manage.py shell << PYEOF
>>>>>>> origin/main
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
    print('Superuser created')
else:
    print('Superuser already exists')
<<<<<<< HEAD
EOF

# Collect static files
echo "Collecting static files..."
python manage.py collectstatic --noinput

# Start server
echo "Starting Django development server..."
exec python manage.py runserver 0.0.0.0:8000
=======
PYEOF

    # Collect static files
    echo "Collecting static files..."
    python manage.py collectstatic --noinput

    # Start server
    echo "Starting Django development server..."
    exec python manage.py runserver 0.0.0.0:8000
fi
>>>>>>> origin/main
