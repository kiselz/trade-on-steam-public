#!/bin/bash
echo "Running a script, args: $1 $2 $3"
source .venv/bin/activate
python3 -m src.api.tm_market.scripts.auto_buying $1 $2 $3
