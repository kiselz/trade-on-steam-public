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
from .config import get_config
from .utils import save_json, measure_time
from .proxies_handler import ProxiesHandler
from .db.db import Database
from datetime import datetime
import json
import os
import asyncio
import time


@measure_time
def get_sale_stats(start_ts: int, end_ts: int, tracking_id: str = None):
    tm_market = TmMarketApi()
    sale_stat = tm_market.get_sale_stat(start_ts, end_ts, 'csgo', tracking_id)
    print('saving sale stats to src/sale_stat.json')
    save_json(sale_stat, 'sale_stat.json')



if __name__ == "__main__":
    # s = Skinport()
    # history = s.get_sale_history(730, 'EUR', False)
    # save_json(history, 'api/skinport/info/history.json')

    l = Lis_Skins()
    l.get_market_export(AppIds.CSGO, 'unlocked')
    # items = l.get_items_with_most_discount('csgo', 1)
    # print(f'items = {items}')

    # buy_list_gamerpay_to_steam(120000, 'csgo', 97.0)
    # buy_list_skinport_to_tm(100000, 'csgo', False)
    # buy_list_lis_skins_to_tm(300000, AppIds.CSGO.value)
    # buy_list_skinport_to_steam(100000, 'csgo', False)
    # buy_list_steam_to_tm(250000, 'csgo')
    # buy_list_tm_to_steam(250000, 'csgo')

    # buy_list_steam_to_manncostore(1000000, 'tf2', 90)
    # buy_list_mannco_to_steam(1000000, 'tf2', 90)

    # buy_list_steam_to_tm(-1, 'csgo')
    

    # steam = SteamApi()
    # print(steam.get_user_inventory(AppIds.CSGO.value, 2, filter_options={'marketable': True}))
    #
    """
    tm = TmMarketApi()
    balance = tm.get_balance()
    buy_list_tm_to_steam_v2(balance, AppIds.CSGO)
    """

    # tm = TmMarketApi(create_cloud_scraper=True)
    # hash_name = 'Charm | Die-cast AK'
    # sales = tm.get_item_latest_sales('csgo', hash_name)
    # last_month_history = tm.filter_history(sales, 'month')
    # # print(f'last month history of {hash_name}: {last_month_history}')
    # print(f'len of last month history of {hash_name}: {len(last_month_history)}')
    # sell_rate = tm.get_sales_per_day(last_month_history, 30)
    # print(f'daily sell rate of {hash_name}: {sell_rate:2f}')
    #             sell_rate = {sell_rate}, \
    # a = f'UPDATE tm_market \
    #             WHERE market_hash_name = \'{hash_name}\''
    # print(a)
    # item_offers = tm.get_all_offers(AppIds.CSGO, Currency.RUB)
    # save_json(item_offers["Cmdr. Mae 'Dead Cold' Jamison | SWAT"], 'item_offer.json')

    # buy_list_steam_to_manncostore(260000, 'tf2', 90)
    # buy_list_mannco_to_steam(250000, 'tf2', 92)

    # scrape_hash_names()

    # iterate_buy_info()

    # mannco = Manncostore()
    # balance = mannco.get_balance()
    # print(f'current mannco balance: {balance}')
    # buy_prices = mannco.get_price_table(AppIds.TF2)
    # print(f'buy prices {buy_prices}')


    # start_date = datetime(year=2024, month=10, day=26)
    # end_date = datetime.now()
    # get_sale_stats(int(start_date.timestamp()), int(end_date.timestamp()))
    # items = get_trading_items()

    # steam = SteamApi()
    # steam.get_last_month_sale_info(730, 'SSG 08 | Mainframe 001 (Battle-Scarred)')
    # steam.buy_in_game_item(AppIds.CSGO, 4923, 1)
    # print(steam.get_asset_class_info(570, [4794]))

    # config = get_config()
    # print(get_new_cookies(config['steam-api']['refresh_tokens']['chatthong']))

    # update_trading_item('SSG 08 | Mainframe 001 (Well-Worn)', '4.39', '4.39', '4.17')

    # steam = SteamApi()
    # items = steam.scrape_in_game_items(AppIds.TF2, 'RUB', False)
    # save_json(items, 'tf2_ingame_items.json')

    # url = 'https://steamcommunity.com/market/search/?appid=730'
    # html = steam.make_request(url=url, method='get', get_json=False, too_much_requests_pause_sec=10, use_proxy=False)
    # steam.cancel_buy_order(7189035677)
    # print(steam.get_user_inventory(730))
    # print(steam.get_my_sell_listings())
    # print(steam.get_my_buy_orders())
    # print(steam.create_buy_order(AppIds.CSGO, 'Galil AR | Cold Fusion (Well-Worn)', Currency.RUB, 100, 1))
    # print(steam.get_balance())
    # print(steam.get_user_inventory(730))    

    # db = Database()
    # db.get_all_tm_sell_orders()

