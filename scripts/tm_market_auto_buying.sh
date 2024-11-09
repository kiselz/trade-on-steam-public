#!/bin/zsh

echo "Activating a virtual environment"
source venv/bin/activate
echo "Running a script"
python3 -m src.api.tm_market.scripts.auto_buying
