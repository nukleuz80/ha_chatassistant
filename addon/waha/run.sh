#!/bin/sh
# Start WAHA with the API key from the app options; data stays in /data.
set -e
OPTIONS=/data/options.json
API_KEY=$(node -e "process.stdout.write(String(require('$OPTIONS').api_key || ''))")
LOG_LEVEL=$(node -e "process.stdout.write(String(require('$OPTIONS').log_level || 'info'))")
if [ ${#API_KEY} -lt 16 ]; then
  echo "[waha] Bitte in den App-Optionen einen api_key mit mindestens 16 Zeichen setzen."
  exit 1
fi
mkdir -p /data/sessions /data/files
export WAHA_API_KEY="$API_KEY"
export WHATSAPP_API_KEY="$API_KEY"
export WHATSAPP_DEFAULT_ENGINE=GOWS
export WAHA_LOCAL_STORE_BASE_DIR=/data/sessions
export WHATSAPP_FILES_FOLDER=/data/files
export WHATSAPP_RESTART_ALL_SESSIONS=True
export WAHA_RESTART_ALL_SESSIONS=True
export WAHA_DASHBOARD_USERNAME=admin
export WAHA_DASHBOARD_PASSWORD="$API_KEY"
export WHATSAPP_SWAGGER_USERNAME=admin
export WHATSAPP_SWAGGER_PASSWORD="$API_KEY"
export WAHA_LOG_LEVEL="$LOG_LEVEL"
export WAHA_PRINT_QR=False
exec /entrypoint.sh
