#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="/home/ubuntu/projects/paper-radar"
OUTPUT_DIR="/home/ubuntu/.openclaw/workspace/outputs/paper-radar"
LOG_DIR="$OUTPUT_DIR/logs"
mkdir -p "$LOG_DIR"

TODAY="$(date +%F)"
LOG_FILE="$LOG_DIR/collector-$TODAY.log"

{
  echo "===== Daily Paper Radar collector started at $(date -Is) ====="
  python3 "$PROJECT_DIR/paper_radar.py" \
    --config "$PROJECT_DIR/config.json" \
    --output-dir "$OUTPUT_DIR"
  echo "===== Daily Paper Radar collector finished at $(date -Is) ====="
} 2>&1 | tee -a "$LOG_FILE"
