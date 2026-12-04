#!/bin/sh
set -eu
python manage.py migrate --noinput
python manage.py collectstatic --noinput --verbosity 0
python manage.py shell < /opt/runtime/bootstrap.py
exec python manage.py runserver --noreload --insecure 0.0.0.0:8080
