#!/usr/bin/env bash
# Compatibility entrypoint for existing ECC installations.
set -euo pipefail
exec bash "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/install_engineering_stack.sh" "$@"
