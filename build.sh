#!/usr/bin/env bash
# Exit on error
set -o errexit

echo "Installing project dependencies..."
pip install -r requirements.txt

echo "Collecting static files with WhiteNoise..."
python manage.py collectstatic --no-input

echo "Applying production PostgreSQL migrations..."
python manage.py migrate
