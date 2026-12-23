#!/usr/bin/env bash
# Starts the studio server (the API, and the built interface at /).
#
# Usage: scripts/studio-backend.sh [--host H] [--port P] [--projects-dir DIR]
#                                  [--allow-host NAME] [--no-browser]
# Defaults: 127.0.0.1:8765, projects in ~/llgambits-projects.
set -euo pipefail

cd "$(dirname "$0")/.."
exec uv run python -m src.studio "$@"
