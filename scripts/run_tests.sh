echo "Activating a virtual environment"
source venv/bin/activate

export PYTHONPATH="$PYTHONPATH:./"

echo "Running tests..."
pytest tests/test_csgo_inventory_manager.py -v