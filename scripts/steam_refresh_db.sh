#!/bin/bash
echo "Setting up proxies"
../PhantomProxy/setup_proxies.sh
deactivate

echo "Activating a virtual environment"
source venv/bin/activate

echo "Testing proxies"
python3 -m src.proxies_handler.test_proxies

echo "Refreshing the steam market database"
python3 -m src.api.steam.scripts.refresh_db $1 $2