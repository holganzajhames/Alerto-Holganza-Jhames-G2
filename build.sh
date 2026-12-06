#!/usr/bin/env bash
set -euo pipefail
python -m pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
if [[ "${DEMO_SEED:-False}" == "True" ]]; then
    python manage.py seed_deployment_demo
fi
