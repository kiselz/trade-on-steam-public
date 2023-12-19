from .trading_schemes.trading_schemes import buy_list_gamerpay_to_tm
from .trading_schemes.trading_schemes import buy_list_steam_to_tm
from .trading_schemes.trading_schemes import buy_list_tm_to_steam
from .trading_schemes.trading_schemes import buy_list_skinport_to_tm
from .trading_schemes.trading_schemes import buy_list_skinport_to_steam
from .trading_schemes.trading_schemes import buy_list_lis_skins_to_tm
from .info_handler.info_handler import scrape_hash_names, iterate_buy_info
from .api.steam.steam_api import SteamApi
from .api.tm_market.tm_market_api import TmMarketApi
from .googledocs.googledocs import get_sell_prices_trading
from .db.db import Database
from .api.skinport.skinport import Skinport
import json
import os
import asyncio
import time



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



def get_sale_stats(start_ts: int, end_ts: int):
    tm_market = TmMarketApi()
    sale_stat = tm_market.get_sale_stat(start_ts, end_ts, 'csgo')
    save_json(sale_stat, 'sale_stat.json')

if __name__ == "__main__":
    # buy_list_gamerpay_to_tm(150000, 'csgo')
    # buy_list_skinport_to_tm(100000, 'csgo', False)
    # buy_list_lis_skins_to_tm(300000, 'csgo')
    # buy_list_skinport_to_steam(100000, 'csgo', False)
    buy_list_steam_to_tm(280000, 'dota2')
    # buy_list_tm_to_steam(10000)

    # get_sale_stats(1, 1)

    # iterate_buy_info()
