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



# filter_items_info('../../trading_schemes/items_info.json', True)
# with Browser(headless=True) as browser:
    # gamerpay = GamerPayMarket(browser)

    # gamerpay.get_items_with_most_discount_browser(100)


# buy_list_gamerpay_to_tm(150000, 'csgo')
# buy_list_skinport_to_tm(100000, 'csgo', False)
# buy_list_lis_skins_to_tm(300000, 'csgo')
# buy_list_skinport_to_steam(100000, 'csgo', False)

buy_list_steam_to_tm(280000, 'dota2')
# buy_list_tm_to_steam(10000)

# iterate_buy_info()

"""statistics for day"""
# start_ts = 1701385200
# end_ts = 1702854000
# tm_market = TmMarketApi()
# sale_stat = tm_market.get_sale_stat(start_ts, end_ts, 'csgo')
# save_json(sale_stat, 'sale_stat.json')

# scrape_hash_names()

# db = Database()
# print(len(db.get_hash_names()))

# sale_history = tm.get_item_sale_history_old('rust', 'Ghillie Suit Jacket')
# print(sale_history)



# tm = TmMarketApi()
# _, history = tm.get_item_last_50_sales('csgo', 'MAC-10 | Ensnared (Minimal Wear)')
# history = tm.filter_history(history, 'week')
# tm.get_sales_per_day(history)


# skinport = Skinport()
# # skinport.get_items(730, 'EUR', True, False)
# # items = skinport.get_items_out_of_stock(730, 'EUR')
# history = skinport.get_sale_history(730, 'EUR', False)
# print(history)

# skinport = Skinport()
# skinport.search(730, 'glock', 1)