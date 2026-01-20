#!/bin/bash
# Setup cron job for ordo worker
#
# Usage: ./scripts/setup_cron.sh [interval_minutes]
#
# Default: run every 5 minutes

INTERVAL=${1:-5}
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

CRON_CMD="*/$INTERVAL * * * * cd $PROJECT_DIR && .venv/bin/python -m ordo.worker.processor >> /var/log/ordo-worker.log 2>&1"

echo "Adding cron job to run ordo worker every $INTERVAL minutes:"
echo "$CRON_CMD"
echo

# Add to crontab (avoiding duplicates)
(crontab -l 2>/dev/null | grep -v "ordo.worker.processor"; echo "$CRON_CMD") | crontab -

echo "Done. Current crontab:"
crontab -l | grep ordo
