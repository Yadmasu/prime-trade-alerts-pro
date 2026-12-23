#!/bin/sh
set -eu
cd "${DATA_DIR:-/data}"
case "${DRY_RUN:-true}:${ALERTS_VERIFIED:-false}" in
  false:true) export DRY_RUN=false ;;
  *) export DRY_RUN=true ;;
esac
export AUTO_TRADE=false BILLING_ENABLED=false
export RUN_ONCE=false
exec python -u /app/scanner.py
