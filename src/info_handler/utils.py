import os
import json

def print_item_info(item_name: str, steam_price: int, steam_url: str, 
                    tm_market_price, tm_market_url: str, description: str = None):
    """
    Output item info
    """

    print(f'{item_name}:')
    print(f'Steam Price: {steam_price}')
    print(f'TM Market Price: {tm_market_price}')
    print(f'Steam Market Url: {steam_url}')
    print(f'TM Market Url: {tm_market_url}')
    if description:
        print(description)
    print('--------------')
    print('\n')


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

