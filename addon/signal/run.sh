#!/bin/sh
# Start signal-cli-rest-api in json-rpc mode with the account data in /data.
set -e
LOG_LEVEL=$(sed -n 's/.*"log_level": *"\([a-z]*\)".*/\1/p' /data/options.json 2>/dev/null)
mkdir -p /data/signal-cli
chown -R 1000:1000 /data/signal-cli
export SIGNAL_CLI_CONFIG_DIR=/data/signal-cli
export MODE=json-rpc
export LOG_LEVEL="${LOG_LEVEL:-info}"
exec setpriv --reuid=1000 --regid=1000 --init-groups /init
