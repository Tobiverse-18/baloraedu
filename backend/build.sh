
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

echo "Checking production administrator..."

if [ -n "$DJANGO_ADMIN_EMAIL" ] && [ -n "$DJANGO_ADMIN_PASSWORD" ]; then
    python manage.py shell -c '
import os
from apps.accounts.models import User

email = os.environ["DJANGO_ADMIN_EMAIL"].strip().lower()

if User.objects.filter(email=email).exists():
    user = User.objects.get(email=email)
    if not user.is_superuser:
        raise RuntimeError("The administrator email already exists but is not a superuser.")
    print("Production superuser already exists. Skipping creation.")
else:
    User.objects.create_superuser(
        email=email,
        password=os.environ["DJANGO_ADMIN_PASSWORD"],
        first_name=os.environ["DJANGO_ADMIN_FIRST_NAME"],
        last_name=os.environ["DJANGO_ADMIN_LAST_NAME"],
    )
    print("Production superuser created successfully.")
'
else
    echo "No temporary administrator credentials supplied. Skipping creation."
fi

echo "BaloraEdu backend build completed successfully."
