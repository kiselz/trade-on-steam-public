import os
import json
from datetime import datetime
import traceback


def open_json(filename: str):
    dir_ = os.path.abspath(os.path.dirname(__file__))
    file_path = dir_ + f'/{filename}'

    with open(file_path, 'r') as file:
        return json.load(file)

def save_json(object, filename: str) -> None:
    dir_ = os.path.abspath(os.path.dirname(__file__))
    file_path = dir_ + f'/{filename}'

    with open(file_path, 'w') as file:
        json.dump(object, file)

def is_file_present(filename: str):
    dir_ = os.path.abspath(os.path.dirname(__file__))
    file_path = dir_ + f'/{filename}'
    return os.path.isfile(file_path)


def get_last_modification_date(filename: str):
    stream = os.popen(f'date -r {filename}')
    # stream = os.popen(f'pwd')
    output = stream.read()

    return output

def play_coin_sound():
    """
    Plays a coin sound
    """
    _ = os.system('mpg123 src/api/tm_market/scripts/coin.mp3')


# decorator that calculates how long the function was running
def measure_time(func):
    def inner(*args, **kwargs):
        start_time = datetime.now()
        try:
            func(*args, **kwargs)
        except Exception:
            traceback.print_exc()

        end_time = datetime.now()
        work_time_seconds = (end_time - start_time).total_seconds()
        work_time_hours = int(work_time_seconds / 3600) 
        work_time_minutes = int((work_time_seconds % 3600) / 60)
        work_time_seconds =  (work_time_seconds % 3600) % 60
        print(f'Method worked for {work_time_hours} hours {work_time_minutes} mins and {work_time_seconds:.2f} seconds')

    return inner
