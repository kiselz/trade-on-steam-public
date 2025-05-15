echo "Starting a script, input number: $1"
uv run -m src.api.tm_market.scripts.refresh_db $1
