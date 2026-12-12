#!/usr/bin/env bash
set -euo pipefail

echo "Installing Astra Bloomberg Terminal..."
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip -q
pip install -e . -q

echo ""
echo "Running quick smoke check (offline snapshot, zero API keys required)..."
astraterm quote NVDA --offline
echo ""
echo "Ready! Launch the live Web Terminal:"
echo "  source .venv/bin/activate && astra-terminal launch"
