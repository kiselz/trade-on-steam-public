#!/bin/bash

echo "Setting up proxies"
cd ../PhantomProxy && ./setup_proxies.sh 20

cd ../trade-on-steam
echo "Testing proxies"
uv run -m src.proxies_handler.test_proxies

echo "Refreshing the steam market database"
uv run -m src.api.steam.scripts.refresh_db $1 $2

# echo "Creating buy orders"
# uv run -m src.api.steam.scripts.auto_buying
