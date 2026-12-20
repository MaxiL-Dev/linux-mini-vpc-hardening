#!/usr/bin/env bash
set -euo pipefail

OPS_API_BIND="${OPS_API_BIND:-127.0.0.1}"
OPS_API_PORT="${OPS_API_PORT:-8080}"

RESPONSE="$(curl -fsS --max-time 3 "http://${OPS_API_BIND}:${OPS_API_PORT}/health")"
echo "ops-healthcheck OK: ${RESPONSE}"
