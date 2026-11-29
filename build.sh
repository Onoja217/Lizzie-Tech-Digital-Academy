#!/usr/bin/env bash
set -o errexit
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py collectstatic --noinput
# Database migrations are a controlled release operation; never run them during image/build creation.
