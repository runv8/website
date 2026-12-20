#!/bin/sh
# Check the built site (default: public/ here, or $SITE_OUT).
#
#   sh check.sh [site-dir]
set -eu
ROOT=$(cd "$(dirname "$0")" && pwd)
command -v python3 >/dev/null 2>&1 || { echo "check.sh: missing command: python3" >&2; exit 1; }
exec python3 -I "$ROOT/check.py" "${1:-${SITE_OUT:-$ROOT/public}}"
