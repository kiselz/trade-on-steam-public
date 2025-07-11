from .api.lis_skins.lis_skins import LisSkins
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
from .api.steam.enums import AppIds
from .api.tm_market.tm_market_api import TmMarketApi
from .googledocs.googledocs import get_trading_items, update_trading_item
from .db.db import Database
from .api.skinport.skinport import Skinport
from .api.marketplace.marketplace import Marketplace
from .api.manncostore.manncostore import Manncostore 
from .api.steam.steam_session import get_cookies, get_new_cookies
from .api.steam.enums import AppIds, Currency
from .api.steam.tradeoffer_manager import TradeOfferManager
from .api.steam.scripts.find_good_items import process_item
from .api.buff163 import Buff163
from .config import get_config
from .utils import save_json, measure_time, kill_script
from .proxies_handler import ProxiesHandler
from .db.db import Database, timedelta
from datetime import datetime
from http.cookiejar import FileCookieJar, LWPCookieJar, CookieJar, Cookie
import psutil
import json
import os
import asyncio
import time


@measure_time
def get_sale_stats(start_ts: int, end_ts: int, tracking_id: str = ''):
    tm_market = TmMarketApi()
    sale_stat = tm_market.get_sale_stat(start_ts, end_ts, 'csgo', tracking_id)
    print('saving sale stats to src/sale_stat.json')
    save_json(sale_stat, 'sale_stat.json')

@measure_time
def test_db():
    db = Database()

    hash_names = db.get_hash_names()
    for hash_name in hash_names:
        tm_market_info = db.get_tm_market_info(hash_name)
        if tm_market_info is None:
            print(f'No tm market info for "{hash_name}" skin')

    # db.add_steam_market_info(
    #     'test', -1, -1, -1, -1, -1, -1, 'fuckyou.com', -1, [['Nov 19 2019 01: +0', 142.872, '121']]
    # )

    # sell_orders = db.get_tm_sell_orders('Recoil Case', 9999)
    # db.add_steam_market_info('test', -1, -1, -1.0, -1, -1, -1., 'nooo', -1, [])
    # db.add_tm_market_info('test', -1., -1, -1, 'nourl.com222')
    # db.add_tm_market_sell_orders('test', {}, -1)
    # db.add_tm_market_supply_info('test', -1, -1, -1, 'fakedata', 'fakedata', 'fakedata', False)

def test_psutil():
    # Check if another instance is already running
    for process in psutil.process_iter(['cmdline']):
        cmdline = process.info['cmdline']
        if 'src.api.tm_market.scripts.auto_buying' in cmdline and 'relist' in cmdline:
            print(f'cmdline = ', cmdline)
            print("Another instance of relisting script is already running. Exiting...")
            return


if __name__ == "__main__":
    s = SteamApi()
    s1 = s.get_sale_info(730, 'Recoil Case')
    print(s1)

    # buy_orders = steam.get_my_buy_orders()
    # print(f'buy orders:', buy_orders)

    # is_killed = kill_script('src.api.tm_market.scripts.auto_selling')
    # print('is killed = ', is_killed)

    # test_psutil()
    # test_db()

    # get_trading_items()

    # t = TmMarketApi()
    # sale_items = t.get_items_on_sale('csgo')['items']
    # print(sale_items)

    # db.add_steam_market_info('test', -1, -1, -1.0, -1, -1, -1., 'nooo', -1, [])
    # db.add_tm_market_info('test', -1., -1, -1, 'nourl.com222')
    # db.add_tm_market_sell_orders('test', {}, -1)
    # hash_name_ids = db.get_hash_names_ids()
    # print('hash names ids', hash_name_ids)

    # db_id = db.get_hash_name_id('Recoil Case')
    # print('type of db.get_hash_name_id', type(db_id))
    # db_id_2 = hash_name_ids['Recoil Case']
    # print('get_hash_name_id =', db_id, 'db.get_hash_names_ids[] =', db_id_2)

    # m.accept_trade_offer('8023725508')
    # time.sleep(1)
    # m.accept_trade_offer('8023725518')
    # time.sleep(1)
    # m.accept_trade_offer('8023725544')
    # inventory = steam.get_user_inventory(app_id=AppIds.CSGO.value, context_id=2)
    # print(f'inventory: {inventory}')
    # print(f'orders: {orders}')
    # tm = TmMarketApi()
    # print(tm.trade_request_give_p2p_all())
