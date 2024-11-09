echo "Activating a virtual environment"
source venv/bin/activate
echo "Starting a script, input number: $1"
python3 -m src.api.tm_market.scripts.refresh_db $1
