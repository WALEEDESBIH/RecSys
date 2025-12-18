#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/django_app"

python3 -m venv .venv || true
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r ../requirements.txt

python manage.py migrate
python manage.py runserver 0.0.0.0:8000
