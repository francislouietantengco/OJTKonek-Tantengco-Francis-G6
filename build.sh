#!/usr/bin/env bash
# Render build command:  ./build.sh
# Installs packages, collects static files for WhiteNoise and applies migrations to the
# hosted Supabase database (DATABASE_URL is set in Render's environment variables).
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
