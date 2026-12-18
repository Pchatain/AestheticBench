#!/bin/bash
# One-time setup: save your OpenRouter key, install dependencies, run the tests.
set -e
cd "$(dirname "$0")"

if ! grep -q "^OPENROUTER_API_KEY=" .env.local 2>/dev/null; then
    echo "Get an OpenRouter API key from https://openrouter.ai/keys"
    read -r -p "Paste it here: " api_key
    [ -n "$api_key" ] || { echo "No key given"; exit 1; }
    echo "OPENROUTER_API_KEY=$api_key" >> .env.local
    echo "Saved to .env.local (gitignored)."
fi

command -v uv >/dev/null || { echo "Install uv first: https://docs.astral.sh/uv/getting-started/installation/"; exit 1; }
uv sync

if command -v npm >/dev/null; then
    (cd web && npm install)
else
    echo "npm not found: the web labelling app (web/) won't run until Node.js is installed."
fi

make test
echo
echo "Done. Commands that call OpenRouter need the key loaded, e.g.:"
echo "  uv run --env-file .env.local aestheticbench judge --dry-run"
