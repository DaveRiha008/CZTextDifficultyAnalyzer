#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -f ".venv/bin/python" ]; then
    echo "[ERROR] Virtual environment not found. Please run ./setup.sh (or bash setup.sh) first."
    exit 1
fi

echo "Running batch text difficulty analysis on data/game_texts/..."
echo ""
.venv/bin/python -m src.batch_export

echo ""
echo "[DONE] Results saved to:"
echo "  - output/texts_metrics.csv"
echo "  - output/texts_audit.json"
