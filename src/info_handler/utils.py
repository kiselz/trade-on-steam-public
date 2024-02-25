import os
import json

def print_item_info(item_name: str, buy_price: int, buy_url: str, 
                    sell_price, sell_url: str, description: str = None):
    """
    Output item info
    """

    print(f'{item_name}:')
    print(f'Buy service price: {buy_price}')
    print(f'Sell service price: {sell_price}')
    print(f'Buy service Url: {buy_url}')
    print(f'Sell service Url: {sell_url}')
    if description:
        print(description)
    print('--------------')


def get_output_filename(buy_place, sell_place, game, prefix = None):
    buy_place_name = buy_place.__class__.__name__
    sell_place_name = sell_place.__class__.__name__
    return f'{prefix+"_" if prefix is not None else ""}{buy_place_name}_to_{sell_place_name}.json'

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

def play_coin_sound():
    """
    Plays a coin sound
    """
    os.system('mpg123 src/api/tm_market/scripts/coin.mp3')