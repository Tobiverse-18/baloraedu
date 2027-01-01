
#!/usr/bin/env bash

set -o errexit

echo "Installing Python dependencies..."
python -m pip install -r requirements.txt

echo "Collecting static files..."
python manage.py collectstatic --no-input

echo "Applying database migrations..."

if [ -n "$MIGRATION_DATABASE_URL" ]; then
    DATABASE_URL="$MIGRATION_DATABASE_URL" python manage.py migrate --noinput
else
    python manage.py migrate --noinput
fi

echo "BaloraEdu backend build completed successfully."
