#!/bin/bash

echo "Add to PATH node's location"
export PATH="$PATH:/opt/homebrew/bin"

echo "Activating a virtual environment"
source venv/bin/activate

python3 -m src.api.steam.scripts.refresh_db
