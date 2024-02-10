import os
import json

def open_json(filename):
    dir_ = os.path.abspath(os.path.dirname(__file__))
    file_path = dir_ + f'/{filename}'

    with open(file_path, 'r') as file:
        return json.load(file)

def save_json(object, filename):
    dir_ = os.path.abspath(os.path.dirname(__file__))
    file_path = dir_ + f'/{filename}'

    with open(file_path, 'w') as file:
        json.dump(object, file)

def get_last_modification_date(filename: str):
    stream = os.popen(f'date -r {filename}')
    # stream = os.popen(f'pwd')
    output = stream.read()

    return output

def play_coin_sound():
    """
    Plays a coin sound
    """
    os.system('mpg123 src/api/tm_market/scripts/coin.mp3')