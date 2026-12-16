#!/usr/bin/env bash
# Runs the studio interface.
#
# Usage:
#   scripts/studio-frontend.sh          development server with hot reload
#                                       (http://localhost:5173), forwarding /api
#                                       to the studio server on STUDIO_API
#                                       (default http://127.0.0.1:8765)
#   scripts/studio-frontend.sh build    builds studio/dist, which the studio
#                                       server then serves at /
#
# Installs the npm packages first when they are missing or older than the lockfile.
set -euo pipefail

cd "$(dirname "$0")/../studio"

if [[ ! -d node_modules || package-lock.json -nt node_modules ]]; then
  npm ci
fi

case "${1:-dev}" in
  dev) shift || true; exec npm run dev -- "$@" ;;
  build) exec npm run build ;;
  *) echo "Unknown command: $1 (use dev or build)" >&2; exit 2 ;;
esac
