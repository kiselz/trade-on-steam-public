#!/bin/bash

echo "Setting up proxies"
cd ../PhantomProxy && ./setup_proxies.sh 40

cd ../trade-on-steam
echo "Testing proxies"
uv run -m src.proxies_handler.test_proxies

echo "Started refreshing of tm sales full history"
uv run -m src.api.tm_market.scripts.refresh_full_sale_history
