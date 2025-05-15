#!/bin/bash

echo "Add to PATH node's location"
export PATH="$PATH:/usr/bin"

echo "Starting a script"
uv run -m src.api.steam.scripts.withdraw_tradable_items_from_caskets
