#!/bin/zsh

echo "Add to PATH node's location"
export PATH="$PATH:/usr/bin"

echo "Activating a virtual environment"
source venv/bin/activate

echo "Running a script, args: $1 $2"
python3 -m src.api.tm_market.scripts.auto_buying $1 $2
