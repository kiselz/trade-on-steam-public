#!/bin/bash

echo "Setting up proxies"
cd ../PhantomProxy && ./setup_proxies.sh 20 &> /dev/null

cd ../trade-on-steam
echo "Testing proxies"
uv run -m src.proxies_handler.test_proxies
