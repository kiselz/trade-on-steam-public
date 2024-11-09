echo "Activating a virtual environment"
source venv/bin/activate

echo "Running a script"
python3 -m src.api.steam.scripts.auto_buying
