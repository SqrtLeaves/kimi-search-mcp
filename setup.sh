#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Creating virtual environment..."
python3 -m venv .venv

echo "Installing dependencies..."
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

echo ""
echo "Setup complete."
echo ""
echo "Next steps:"
echo "1. Create a minimax_key file in this folder with your MiniMax API key."
echo "2. Copy mcp.json.example to ~/.kimi-code/mcp.json and update the absolute paths."
echo "3. Add the permission rule from README.md to ~/.kimi-code/config.toml."
echo "4. Restart Kimi Code and run /mcp to verify."
