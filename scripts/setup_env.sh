#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=== DataFlow Pro: Environment Setup ==="
echo "Project directory: $PROJECT_DIR"

# Create virtual environment
if [ ! -d "$PROJECT_DIR/.venv" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv "$PROJECT_DIR/.venv"
fi

source "$PROJECT_DIR/.venv/bin/activate"

echo "Installing dependencies..."
pip install --upgrade pip -q
pip install -r "$PROJECT_DIR/requirements.txt" -q
pip install -r "$PROJECT_DIR/requirements-dev.txt" -q
pip install -r "$PROJECT_DIR/dashboard/requirements.txt" -q

# Copy .env.example if .env doesn't exist
if [ ! -f "$PROJECT_DIR/.env" ]; then
    cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
    echo "Created .env from .env.example - please update with your credentials"
fi

# Create data directory
mkdir -p "$PROJECT_DIR/data"

# Install dbt packages
echo "Installing dbt packages..."
cd "$PROJECT_DIR/dbt_project" && dbt deps 2>/dev/null || echo "dbt deps skipped (configure profiles.yml first)"

echo ""
echo "=== Setup Complete ==="
echo "Activate environment: source .venv/bin/activate"
echo "Download data:        make download"
echo "Run pipeline:         make pipeline"
