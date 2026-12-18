#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "${PYTEST_ONLY:-0}" == "1" ]]; then
    exec "$@"
fi

"${SCRIPT_DIR}/container-init.sh"
exec "$@"
