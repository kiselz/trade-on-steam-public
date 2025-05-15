export PYTHONPATH="$PYTHONPATH:./"

echo "Running tests..."
uv run pytest tests/test_csgo_inventory_manager.py -v
