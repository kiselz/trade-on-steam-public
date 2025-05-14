#!/bin/bash

echo "Setting up proxies"
cd ../PhantomProxy && ./setup_proxies.sh

echo "Activating a trade-steam virtual environment"
cd ../trade-on-steam
source venv/bin/activate

echo "Testing proxies"
python3 -m src.proxies_handler.test_proxies

echo "Refreshing the steam market database"
python3 -m src.api.steam.scripts.refresh_db $1 $2

echo "Creating buy orders"
python3 -m src.api.steam.scripts.auto_buying
