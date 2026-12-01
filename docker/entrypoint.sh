#!/bin/sh
# Prepare the data directory as root, then run the app as 1000:100.
set -eu

DATA_DIR="${DATA_DIR:-/data}"
mkdir -p "$DATA_DIR"
chown -R 1000:100 "$DATA_DIR"

exec setpriv --reuid=1000 --regid=100 --clear-groups -- \
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'
