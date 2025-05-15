#!/bin/bash
echo "Running a script, args: $1 $2 $3"
uv run -m src.api.tm_market.scripts.auto_buying $1 $2 $3
