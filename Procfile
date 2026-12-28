web: python manage.py migrate --noinput && gunicorn asset_management.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120
worker: celery -A asset_management worker -l info
beat: celery -A asset_management beat -l info
