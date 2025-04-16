from .api.lis_skins.lis_skins import Lis_Skins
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
from .api.steam.scripts.find_good_items import process_item
from .api.buff163 import Buff163
from .config import get_config
from .utils import save_json, measure_time
from .proxies_handler import ProxiesHandler
from .db.db import Database, timedelta
from datetime import datetime
from http.cookiejar import FileCookieJar, LWPCookieJar, CookieJar, Cookie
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



if __name__ == "__main__":
    db = Database()
    start_dt = datetime(year=2025, month=2, day=1)
    start_ts = int(start_dt.timestamp())
    end_dt = datetime(year=2025, month=2, day=8)
    end_ts = int(end_dt.timestamp())
    before_db_call_dt = datetime.now()
    orders = db.get_all_tm_sell_orders(start_ts=start_ts, end_ts=end_ts)
    after_db_call_dt = datetime.now()
    call_duration = after_db_call_dt - before_db_call_dt
    call_duration_seconds = (call_duration).total_seconds()
    print(f'duration of calling of db: {call_duration_seconds} seconds')
    # print(f'orders: {orders}')
