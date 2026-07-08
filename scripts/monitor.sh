#!/usr/bin/env bash
set -euo pipefail
# Quick health check for container monitoring.
# Returns 0 if healthy, 1 otherwise.
# Usage: ./scripts/monitor.sh [container_name]

CONTAINER="${1:-phoenix-scalper-aws}"

if ! command -v docker &> /dev/null; then
    echo "ERROR: docker not found"
    exit 1
fi

if ! docker ps --format '{{.Names}}' | grep -q "^${CONTAINER}$"; then
    echo "ERROR: container ${CONTAINER} is not running"
    exit 1
fi

HEALTH_URL="http://localhost:8080/health"
if curl -sf "$HEALTH_URL" > /dev/null 2>&1; then
    STATUS=$(curl -sf "$HEALTH_URL" | python3 -c "import sys,json; print(json.load(sys.stdin).get('status','unknown'))" 2>/dev/null)
    if [ "$STATUS" = "running" ]; then
        echo "OK: ${CONTAINER} status=${STATUS}"
        exit 0
    fi
    echo "WARN: ${CONTAINER} status=${STATUS}"
    exit 1
fi

LOGS=$(docker logs --tail 5 "$CONTAINER" 2>&1)
if echo "$LOGS" | grep -qi "error\|exception\|traceback"; then
    echo "ERROR: ${CONTAINER} has errors in recent logs"
    echo "$LOGS"
    exit 1
fi

echo "OK: ${CONTAINER} running, no errors in logs"
exit 0
