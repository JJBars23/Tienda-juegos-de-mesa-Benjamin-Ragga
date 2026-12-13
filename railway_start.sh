#!/usr/bin/env bash
set -e

: "${RAILWAY_VOLUME_MOUNT_PATH:?Attach a Railway volume before starting the app}"

mkdir -p "$RAILWAY_VOLUME_MOUNT_PATH/media"

if [ ! -f "$RAILWAY_VOLUME_MOUNT_PATH/db.sqlite3" ]; then
    cp db.sqlite3 "$RAILWAY_VOLUME_MOUNT_PATH/db.sqlite3"
fi

if [ -z "$(find "$RAILWAY_VOLUME_MOUNT_PATH/media" -type f -print -quit)" ]; then
    cp -a media/. "$RAILWAY_VOLUME_MOUNT_PATH/media/"
fi

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}"
