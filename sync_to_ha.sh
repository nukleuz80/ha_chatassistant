#!/bin/bash
# Copy the integration and the card from this repository into Home Assistant.
# Usage: ./sync_to_ha.sh [config dir]   (default: the folder above the repo)
set -e
REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
CONFIG_DIR="${1:-$(dirname "$REPO_DIR")}"
# --inplace: network mounts (SMB/CIFS) refuse rsync's temporary files (mkstemp)
RSYNC=(rsync -rtv --inplace --no-perms --no-owner --no-group)

echo "Syncing ChatAssistant from $REPO_DIR into $CONFIG_DIR ..."
"${RSYNC[@]}" --delete --exclude="__pycache__" --exclude="cards" \
  "$REPO_DIR/custom_components/chatassistant/" "$CONFIG_DIR/custom_components/chatassistant/"
"${RSYNC[@]}" --delete --exclude="history" \
  "$REPO_DIR/custom_components/chatassistant/cards/" "$CONFIG_DIR/www/chatassistant/"

echo "Home Assistant files updated successfully from repository."
