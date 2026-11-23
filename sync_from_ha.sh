#!/bin/bash
set -e
REPO_DIR="/config/ha_chatassistant_repo"

echo "Syncing ChatAssistant files from Home Assistant..."
rsync -av --delete --exclude="__pycache__" /config/custom_components/chatassistant/ "$REPO_DIR/custom_components/chatassistant/"
rsync -av --delete --exclude="history" /config/www/chatassistant/ "$REPO_DIR/custom_components/chatassistant/cards/"

echo "ChatAssistant repository synchronized successfully."
