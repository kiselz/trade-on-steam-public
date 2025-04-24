#!/bin/bash

echo "Add to PATH node's location"
export PATH="$PATH:/usr/bin"

echo "Activating a virtual environment"
source venv/bin/activate
echo "Starting a script"

python3 -m src.api.steam.scripts.withdraw_tradable_items_from_caskets