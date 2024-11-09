echo "Activating a virtual environment"
source venv/bin/activate
echo "Running a script"
python3 -m src.api.manncostore.scripts.find_good_in_game_items
