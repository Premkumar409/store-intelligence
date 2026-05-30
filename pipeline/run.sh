#!/usr/bin/env bash
set -euo pipefail

python -m pipeline.detect --output data/events.jsonl --pos-output data/pos_transactions.csv "$@"
