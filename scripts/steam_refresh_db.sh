#!/bin/bash

./scripts/setup_and_test_proxies.sh

echo "Refreshing the steam market database"
uv run -m src.api.steam.scripts.refresh_db $1 $2

# echo "Creating buy orders"
# uv run -m src.api.steam.scripts.auto_buying
