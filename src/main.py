from .trading_schemes.trading_schemes import buy_list_gamerpay_to_tm
from .trading_schemes.trading_schemes import buy_list_steam_to_tm
from .trading_schemes.trading_schemes import buy_list_tm_to_steam
from .info_handler.info_handler import scrape_hash_names
from .api.steam.steam_api import SteamApi
from .api.tm_market.tm_market_api import TmMarketApi
from .googledocs.googledocs import get_sell_prices_trading
from .db.db import Database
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


# buy_list_gamerpay_to_tm(100000)

# buy_list_steam_to_tm(120000, 'rust')
# buy_list_tm_to_steam(10000)


# tm_market.get_outbidded_items_on_sale('csgo')

"""outbid outbidded items"""
# tm_market = TmMarketApi()
# r = tm_market.get_items_on_sale('csgo')
# items = r['items']
# for item in items:
#     if item['market_hash_name'] == 'PP-Bizon | Urban Dashed (Well-Worn)' and item['status'] == '1':
#         item_id = item['item_id']
#         tm_market.set_price('csgo', item_id, 627, 'RUB')
#         time.sleep(1)


"""statistics for day"""
start_ts = 1701730800
end_ts = 1701903600
tm_market = TmMarketApi()
sale_stat = tm_market.get_sale_stat(start_ts, end_ts, 'csgo')
save_json(sale_stat, 'sale_stat.json')

# scrape_hash_names()

# db = Database()
# print(len(db.get_hash_names()))

# tm = TmMarketApi()
# sale_history = tm.get_item_sale_history_old('rust', 'Ghillie Suit Jacket')
# print(sale_history)