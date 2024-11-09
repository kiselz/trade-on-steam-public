#!/bin/bash

echo "Add to PATH node's location"
export PATH="$PATH:/opt/homebrew/bin"

echo "Activating a virtual environment"
source venv/bin/activate

# divide into 2 parts, because long cron jobs always hang up
python3 -m src.api.steam.scripts.refresh_db 0 12000
python3 -m src.api.steam.scripts.refresh_db 12000
