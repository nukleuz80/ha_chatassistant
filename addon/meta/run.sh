#!/bin/sh
set -eu
umask 077
cd /data
export GOMEMLIMIT=256MiB
exec python -u /gateway.py
