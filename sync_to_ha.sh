#!/bin/bash
# Copy the integration (including its card) from this repository into Home Assistant.
# Usage: ./sync_to_ha.sh [config dir]   (default: the folder above the repo)
set -e
REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
CONFIG_DIR="${1:-$(dirname "$REPO_DIR")}"
# --inplace: network mounts (SMB/CIFS) refuse rsync's temporary files (mkstemp)
RSYNC=(rsync -rtv --inplace --no-perms --no-owner --no-group)

echo "Syncing ChatAssistant from $REPO_DIR into $CONFIG_DIR ..."
# The card ships inside the integration (cards/) and is loaded by it (v2.8.1+)
"${RSYNC[@]}" --delete --exclude="__pycache__" \
  "$REPO_DIR/custom_components/chatassistant/" "$CONFIG_DIR/custom_components/chatassistant/"

echo "Home Assistant files updated successfully from repository."
