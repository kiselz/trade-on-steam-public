#!/bin/bash

echo "Activating a virtual environment"
source venv/bin/activate
echo "Starting a script"
#
# divide into 2 parts, because long cron jobs always hang up
python3 -m src.api.steam.scripts.refresh_db 0 12000
python3 -m src.api.steam.scripts.refresh_db 12000
