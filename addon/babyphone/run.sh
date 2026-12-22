#!/bin/sh
set -eu
ulimit -c 0
exec python -B -u /app/server.py
