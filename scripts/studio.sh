#!/usr/bin/env bash
# Builds the interface when it is missing or out of date, then starts the studio.
#
# Usage: scripts/studio.sh [server options]
#        scripts/studio.sh --check-build
#
# The interface is rebuilt when studio/dist/index.html is missing or older than
# any file under studio/src or any of the build's inputs at the top of studio/
# (index.html, package.json, package-lock.json, vite.config.ts,
# svelte.config.js, tsconfig*.json), for instance after a `git pull`. The
# server options are those of scripts/studio-backend.sh. `--check-build` only
# does the build step and exits.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
built="$root/studio/dist/index.html"
inputs=(
  "$root/studio/src"
  "$root/studio/index.html"
  "$root/studio/package.json"
  "$root/studio/package-lock.json"
  "$root/studio/vite.config.ts"
  "$root/studio/svelte.config.js"
  "$root"/studio/tsconfig*.json
)

needs_build() {
  [[ ! -f "$built" ]] ||
    [[ -n "$(find "${inputs[@]}" -newer "$built" -print -quit 2>/dev/null)" ]]
}

if needs_build; then
  echo "Building the interface"
  "$root/scripts/studio-frontend.sh" build
fi

if [[ "${1:-}" == "--check-build" ]]; then
  exit 0
fi
exec "$root/scripts/studio-backend.sh" "$@"
