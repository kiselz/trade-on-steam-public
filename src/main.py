from .trading_schemes.trading_schemes import buy_list_gamerpay_to_steam
from .trading_schemes.trading_schemes import buy_list_steam_to_tm
from .trading_schemes.trading_schemes import buy_list_tm_to_steam
from .trading_schemes.trading_schemes import buy_list_tm_to_steam_v2
from .trading_schemes.trading_schemes import buy_list_skinport_to_tm
from .trading_schemes.trading_schemes import buy_list_skinport_to_steam
from .trading_schemes.trading_schemes import buy_list_lis_skins_to_tm
from .trading_schemes.trading_schemes import buy_list_steam_to_manncostore
from .trading_schemes.trading_schemes import buy_list_mannco_to_steam
from .info_handler.info_handler import scrape_hash_names, iterate_buy_info
from .api.steam.steam_api import SteamApi
from .api.tm_market.tm_market_api import TmMarketApi
from .googledocs.googledocs import get_trading_items, update_trading_item
from .db.db import Database
from .api.skinport.skinport import Skinport
from .api.marketplace.marketplace import Marketplace
from .api.manncostore.manncostore import Manncostore 
from .api.steam.steam_session import get_cookies, get_new_cookies
from .api.steam.enums import AppIds, Currency 
from .config import get_config
from .proxies_handler import ProxiesHandler
from .db.db import Database
from datetime import datetime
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

def get_sale_stats(start_ts: int, end_ts: int, tracking_id: str = None):
    tm_market = TmMarketApi()
    sale_stat = tm_market.get_sale_stat(start_ts, end_ts, 'csgo', tracking_id)
    print('saving sale stats to src/sale_stat.json')
    save_json(sale_stat, 'sale_stat.json')

if __name__ == "__main__":
    # buy_list_gamerpay_to_steam(120000, 'csgo', 97.0)
    # buy_list_skinport_to_tm(100000, 'csgo', False)
    # buy_list_lis_skins_to_tm(300000, 'csgo')
    # buy_list_skinport_to_steam(100000, 'csgo', False)
    # buy_list_steam_to_tm(250000, 'csgo')
    # buy_list_tm_to_steam(250000, 'csgo')

    
    #"""    
    tm = TmMarketApi()
    r = tm.get_balance()
    balance = int(r['money'] * 100)
    buy_list_tm_to_steam_v2(balance, AppIds.CSGO)
    #"""

    # buy_list_steam_to_manncostore(260000, 'tf2', 90)
    # buy_list_mannco_to_steam(250000, 'tf2', 92)

    # scrape_hash_names()

    # iterate_buy_info()

    #start_date = datetime(year=2024, month=7, day=6)
    #end_date = datetime.now()
    #get_sale_stats(int(start_date.timestamp()), int(end_date.timestamp()))

    # items = get_trading_items()

    #steam = SteamApi()
    #print(steam.get_asset_class_info(570, [4794]))

    #config = get_config()
    #print(get_new_cookies(config['steam-api']['refresh_tokens']['chatthong']))

    #update_trading_item('SSG 08 | Mainframe 001 (Well-Worn)', '4.39', '4.39', '4.17')

    #steam = SteamApi()
    #url = 'https://steamcommunity.com/market/search/?appid=730'
    #html = steam.make_request(url=url, method='get', get_json=False, too_much_requests_pause_sec=10, use_proxy=False)
    #steam.cancel_buy_order(7189035677)
    #print(steam.get_user_inventory(730))
    #print(steam.get_my_sell_listings())
    #print(steam.get_my_buy_orders())
    #print(steam.create_buy_order(AppIds.CSGO, 'Galil AR | Cold Fusion (Well-Worn)', Currency.RUB, 100, 1))
    #print(steam.get_balance())
    #print(steam.get_user_inventory(730))    

    #db = Database()
    #db.get_all_tm_sell_orders()
