#!/bin/bash
set -e
REPO_DIR="/config/ha_chatassistant_repo"

echo "Syncing ChatAssistant files from repository into Home Assistant..."
rsync -av --delete --exclude="__pycache__" --exclude="cards" "$REPO_DIR/custom_components/chatassistant/" /config/custom_components/chatassistant/
rsync -av --delete --exclude="history" "$REPO_DIR/custom_components/chatassistant/cards/" /config/www/chatassistant/

echo "Home Assistant files updated successfully from repository."
