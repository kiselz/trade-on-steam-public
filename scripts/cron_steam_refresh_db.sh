#!/bin/bash

echo "Add to PATH node's location"
export PATH="$PATH:/opt/homebrew/bin"

uv run -m src.api.steam.scripts.refresh_db
