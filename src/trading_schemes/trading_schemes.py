from traceback import print_exc
from ..info_handler.info_handler import set_tm_market_info, set_steam_info
from ..info_handler.info_handler import filter_items_info
from ..info_handler.info_handler import choose_skins_for_buying
from ..info_handler.info_handler import calculate_overall_info
from ..info_handler.info_handler import collect_items_info_steam
from ..utils import open_json, play_coin_sound, save_json, get_last_modification_date
from ..info_handler.utils import get_output_filename
from ..api.skinport.skinport import Skinport
from ..api.steam.steam_api import SteamApi
from ..api.tm_market.tm_market_api import TmMarketApi
from ..api.gamerpay.gamerpay import GamerPayMarket
from ..api.manncostore.manncostore import Manncostore
from ..api.steam.enums import AppIds
from ..db.db import Database
from typing import Callable
from datetime import datetime
import os
import time



"""TM MARKET"""
def buy_list_steam_to_tm(app_id: AppIds, filter_item_func: Callable, 
                         collect_buy_place_sale_info: bool = False):
    """
    Get list of skins to buy on steam to sale on tm
    """
    # collect info from both steam and tm market
    start_time = datetime.now()

    # filter_item_func = lambda item: item['buy_place_price'] >= 300 and \
    #                                 item['buy_place_price'] <= 10000 and \
    #                                 item['buy_place_item_listings'][0]['roi'] >= 0 and \
    #                                 item['sell_place_daily_sale_rate'] >= 5

    steam = SteamApi()
    tm_market = TmMarketApi()
    try:
        collect_items_info_steam(steam, tm_market, app_id, 
                                 steam_search_count=32000, 
                                 workers_count=1, 
                                 buy_place_rate_to_rub=1.0, 
                                 sell_place_rate_to_rub=1.0,
                                 filter_item_func=filter_item_func,
                                 collect_buy_place_sale_info=collect_buy_place_sale_info
        )
    except Exception:
        print_exc()

    end_time = datetime.now()
    work_time_seconds = (end_time - start_time).total_seconds()
    work_time_hours = int(work_time_seconds / 3600) 
    work_time_minutes = int((work_time_seconds % 3600) / 60)
    work_time_seconds =  (work_time_seconds % 3600) % 60
    print(f'Method worked for {work_time_hours} hours {work_time_minutes} mins and {work_time_seconds} seconds')
    print(f'saved all data to {get_output_filename(steam, tm_market, app_id.name.lower())}')


    steam_to_tm = open_json(f'info_handler/{get_output_filename(steam, tm_market, app_id.name.lower())}')
    
    filtered_output_filename = get_output_filename(steam, tm_market, app_id.name.lower(), 'filtered')
    filter_items_info(steam_to_tm,
                      True, output_filename=filtered_output_filename,
                      filter_item_func=filter_item_func)

    print(f'saved all filtered data to {filtered_output_filename}')
    
    # choose_skins_for_buying(balance, get_output_filename(steam, tm_market, game, 'filtered'), 
                            # [
                            # ])
    # calculate_overall_info()


def buy_list_tm_to_steam(balance: int, game: str):
    """
    Get list of skins to buy on steam to sale on tm
    """
    tm_market = TmMarketApi()
    steam = SteamApi()

    good_item_conditions = lambda item: item['buy_place_price'] >= 10000 and \
                                    item['buy_place_item_listings'][0]['roi'] >= 20 and \
                                    item['sell_place_daily_sale_rate'] >= 0

    collect_items_info_steam(tm_market, steam, game, 
                             steam_search_count=32000,
                             workers_count=1,
                             buy_place_rate_to_rub=1.0,
                             sell_place_rate_to_rub=1.0,
                             filter_item_func=None,
                             good_item_conditions=good_item_conditions,
                             coin_sound=True)

    steam_to_tm = open_json(f'info_handler/{get_output_filename(tm_market, steam, game, None)}')
    filter_items_info(steam_to_tm,
                      False, filter_item_func=good_item_conditions, 
                      output_filename=get_output_filename(tm_market, steam, game, 'filtered'))
    
    filtered_tm_to_steam = open_json(f'info_handler/{get_output_filename(tm_market, steam, game, "filtered")}')
    choose_skins_for_buying(balance, 'filtered_tm_to_steam.json', [
        
    ])
    calculate_overall_info()

def buy_list_tm_to_steam_v2(balance: int, app_id: AppIds):
    """
    """
    tm_market = TmMarketApi()
    steam = SteamApi()
    db = Database()

    
    steam_prices = steam.get_price_table(app_id.value)

    tm_items_arr = tm_market.get_item_prices(app_id.name.lower(), 'rub')['items']
    tm_items_dict = {}
    for item in tm_items_arr:
        hash_name = item['market_hash_name']
        steam_info = db.get_steam_market_info(hash_name)
        last_week_steam_sales = steam_info[2] if steam_info is not None else 0
        tm_price = int(float(item['price']) * 100)
        tm_items_dict[hash_name] = {
            'hash_name': hash_name,
            'tm_price': tm_price,
            'steam_price': 0,
            'steam_last_week_sales': last_week_steam_sales,
            'tm_url': TmMarketApi.get_market_url(app_id.value, hash_name),
            'steam_url': SteamApi.get_market_url(app_id.value, hash_name)
        }
    
    for hash_name in tm_items_dict:
        tm_items_dict[hash_name]['roi'] = 0

        if hash_name not in steam_prices:
            continue
        steam_price = SteamApi.get_seller_receive_price(steam_prices[hash_name])
        tm_price = tm_items_dict[hash_name]['tm_price']

        roi = ((steam_price - tm_price) / tm_price) * 100
        tm_items_dict[hash_name]['roi'] = roi
        tm_items_dict[hash_name]['steam_price'] = steam_price
    
    tm_items_arr = list(tm_items_dict.values())
    tm_items_arr.sort(key=lambda item: item['roi'], reverse=True)
    save_json(tm_items_arr, 'info_handler/TM_TO_STEAM.json')
    print('saved data to info_handler/TM_TO_STEAM.json')
    
    tm_to_steam = open_json('info_handler/TM_TO_STEAM.json')
    good_item_conditions = lambda item: item['roi'] >= 20 and \
                                        item['tm_price'] >= 5000 and item['tm_price'] <= balance and \
                                        item['steam_last_week_sales'] >= 50
    
    tm_to_steam = list(filter(good_item_conditions, tm_to_steam))
    save_json(tm_to_steam, 'info_handler/FILTERED_TM_TO_STEAM.json')
    print('saved data to info_handler/FILTERED_TM_TO_STEAM.json')


"""MANNCOSTORE MARKET"""
def buy_list_steam_to_manncostore(balance: int, game: str, usd_to_rub_rate: float):
    """
    Get list of skins to buy on steam to sale on manncostore 
    """
    # collect info from both steam and tm market
    start_time = datetime.now()
    filter_item_func = lambda item: item['buy_place_price'] >= 500 and \
                            item['buy_place_item_listings'][0]['roi'] >= 0 and \
                            item['sell_place_daily_sale_rate'] >= 5
    steam = SteamApi()
    manncostore = Manncostore()
    collect_items_info_steam(steam, manncostore, game, 
                            steam_search_count=52000,
                            workers_count=3,
                            buy_place_rate_to_rub=1.0,
                            sell_place_rate_to_rub=usd_to_rub_rate,
                            filter_item_func=filter_item_func)

    end_time = datetime.now()
    work_time_seconds = (end_time - start_time).total_seconds()
    work_time_hours = int(work_time_seconds / 3600) 
    work_time_minutes = int((work_time_seconds % 3600) / 60)
    work_time_seconds =  (work_time_seconds % 3600) % 60
    print(f'Method worked for {work_time_hours} hours {work_time_minutes} mins and {work_time_seconds} seconds')


    steam_to_manncostore = open_json(f'info_handler/{get_output_filename(steam, manncostore, game)}')
    filter_items_info(steam_to_manncostore,
                      True, filter_item_func=filter_item_func,
                      output_filename=get_output_filename(steam, manncostore, game, 'filtered'))
    
    choose_skins_for_buying(balance, get_output_filename(steam, manncostore, game, 'filtered'), 
                            [])
    calculate_overall_info()

def buy_list_mannco_to_steam(balance: int, game: str, usd_to_rub_rate: float):
    """
    Get list of skins to buy on mannco to sale on steam
    """
    steam = SteamApi()
    filter_item_func = lambda item: item['buy_place_price'] >= 500 and \
                                    item['buy_place_item_listings'][0]['roi'] >= 30 and \
                                    item['sell_place_daily_sale_rate'] >= 0
    manncostore = Manncostore()
    collect_items_info_steam(manncostore, steam, game,
                             steam_search_count=52000,
                             workers_count=3,
                             buy_place_rate_to_rub=usd_to_rub_rate,
                             sell_place_rate_to_rub=1.0,
                             filter_item_func=filter_item_func,
                             coin_sound=True
                             )

    mannco_to_steam = open_json(f'info_handler/{get_output_filename(manncostore, steam, game)}')
    filter_items_info(mannco_to_steam,
                    False, filter_item_func=filter_item_func, 
                    output_filename=get_output_filename(manncostore, steam, game, 'filtered'))
    
    filtered_mannco_to_steam = open_json(f'info_handler/{get_output_filename(manncostore, steam, game, "filtered")}')
    choose_skins_for_buying(balance, get_output_filename(manncostore, steam, game, "filtered"), [
        
    ])
    calculate_overall_info()

"""SKINPORT MARKET"""
def buy_list_skinport_to_tm(balance: int, app_id: int, use_cached_info: bool = False):
    """
    Get list of skins to buy on steam to sale on tm
    """

    items_info = open_json('api/skinport/info/items_info.json')
    last_modif_date = get_last_modification_date('src/api/skinport/info/items_info.json')

    set_tm_market_info(items_info, app_id, f'{app_id}_skinport_to_tm.json')

    skinport_to_tm = open_json(f'info_handler/{app_id}_skinport_to_tm.json')
    filter_items_info(skinport_to_tm, True, 10, 999, 1000, 150000, f'filtered_{app_id}_skinport_to_tm.json', 5)

    filtered_skinport_to_tm = open_json(f'info_handler/filtered_{app_id}_skinport_to_tm.json')
    choose_skins_for_buying(balance, f'filtered_{app_id}_skinport_to_tm.json', [

    ])
    calculate_overall_info()


def buy_list_skinport_to_steam(balance: int, game: str, use_cached_info: bool = False):
    """
    Get list of skins to buy on steam to sale on tm
    """

    items_info = open_json('api/skinport/info/items_info.json')
    last_modif_date = get_last_modification_date('src/api/skinport/info/items_info.json')
    print(f'Last update of items_info: {last_modif_date}')

    app_id = SteamApi.get_app_id(game)

    set_steam_info(items_info, app_id, f'{game}_skinport_to_steam.json')


    skinport_to_steam = open_json(f'info_handler/{game}_skinport_to_steam.json')
    filter_items_info(skinport_to_steam, False, 0, 999, 100, 1500000, f'filtered_{game}_skinport_to_steam.json', 1)

    filtered_skinport_to_steam = open_json(f'info_handler/filtered_{game}_skinport_to_steam.json')
    choose_skins_for_buying(balance, f'filtered_{game}_skinport_to_steam.json', [

    ])
    calculate_overall_info()

"""LIS SKINS MARKET"""
def buy_list_lis_skins_to_tm(balance: int, app_id: int, use_cached_info: bool = False):
    """
    get list of skins to buy on steam to sale on tm
    """

    items_info = open_json('api/lis_skins/info/formatted_api_csgo_unlocked.json')
    last_modif_date = get_last_modification_date('api/lis_skins/info/formatted_api_csgo_unlocked.json')
    print(f'last modification date of lis skins items: {last_modif_date}')

    set_tm_market_info(items_info, app_id, f'{app_id}_lis_skins_to_tm.json', 0.01)

    lis_skins_to_tm = open_json(f'info_handler/{app_id}_lis_skins_to_tm.json')

    min_roi = 40
    has_minimum_roi = lambda listings: len(listings) >= 1 and min_roi <= list(map(lambda listing: listing['roi'], listings))[0]
    include_item_conditions = lambda item: has_minimum_roi(item['item_listings'])
    filter_items_info(lis_skins_to_tm, True, 0, 999, 1, 150000, f'filtered_{app_id}_lis_skins_to_tm.json', 0,
                      include_item_conditions)

    filtered_skinport_to_tm = open_json(f'info_handler/filtered_{app_id}_lis_skins_to_tm.json')
    # choose_skins_for_buying(balance, f'filtered_{app_id}_lis_skins_to_tm.json', [
    # ])
    calculate_overall_info()

def buy_list_lis_skins_to_steam(balance: int, app_id: int, use_cached_info: bool = False):
    """
    get list of skins to buy on steam to sale on tm
    """

    items_info = open_json('api/lis_skins/info/formatted_api_csgo_unlocked.json')
    last_modif_date = get_last_modification_date('api/lis_skins/info/formatted_api_csgo_unlocked.json')
    print(f'last modification date of lis skins items: {last_modif_date}')

    set_steam_info(items_info, app_id, f'{app_id}_lis_skins_to_steam.json', 0.01)

    lis_skins_to_steam = open_json(f'info_handler/{app_id}_lis_skins_to_steam.json')

    min_roi = 40
    has_minimum_roi = lambda listings: len(listings) >= 1 and min_roi <= list(map(lambda listing: listing['roi'], listings))[0]
    include_item_conditions = lambda item: has_minimum_roi(item['item_listings'])
    filter_items_info(lis_skins_to_steam, True, 0, 999, 1, 150000, f'filtered_{app_id}_lis_skins_to_steam.json', 0,
                      include_item_conditions)

    filtered_skinport_to_steam = open_json(f'info_handler/filtered_{app_id}_lis_skins_to_steam.json')
    # choose_skins_for_buying(balance, f'filtered_{app_id}_lis_skins_to_steam.json', [
    # ])
    calculate_overall_info()

"""GAMERPAY MARKET"""
def buy_list_gamerpay_to_tm(balance: int, game: str):
    """
    Get list of skins to buy on gamerpay to sale on tm    
    """
    items_info = open_json('api/gamerpay/info/items_info.json')
    last_modif_date = get_last_modification_date('src/api/gamerpay/info/items_info.json')

    print(f'Last update of items_info: {last_modif_date}')
    # set_tm_market_info(items_info, game, 'gamerpay_to_tm.json')

    gamerpay_to_tm = open_json('info_handler/gamerpay_to_tm.json')
    filter_items_info(gamerpay_to_tm, False, 30, 999, 10000, 150000, 'filtered_gamerpay_to_tm.json', 5)

    filtered_gamerpay_to_tm = open_json('info_handler/filtered_gamerpay_to_tm.json')
    choose_skins_for_buying(balance, 'filtered_gamerpay_to_tm.json', [
    ])
    calculate_overall_info()

def buy_list_gamerpay_to_steam(balance: int, game: str, eur_to_rub_rate: float):
    """
    Get list of skins to buy on steam to sale on tm
    """
    gamerpay = GamerPayMarket(None)
    steam = SteamApi()

    good_item_conditions = lambda item: item['buy_place_price'] >= 10000 and \
                                    item['buy_place_item_listings'][0]['roi'] >= 30 and \
                                    item['buy_place_item_listings'][0]['price'] <= balance and \
                                    item['sell_place_daily_sale_rate'] >= 0

    filter_item_func = lambda item: item['buy_place_price'] >= 10000 and \
                                    item['buy_place_item_listings'][0]['roi'] >= 50 and \
                                    item['buy_place_item_listings'][0]['price'] <= balance and \
                                    item['sell_place_daily_sale_rate'] >= 0

    collect_items_info_steam(gamerpay, steam, game, 
                             steam_search_count=32000,
                             workers_count=3,
                             buy_place_rate_to_rub=eur_to_rub_rate,
                             sell_place_rate_to_rub=1.0,
                             filter_item_func=None,
                             good_item_conditions=good_item_conditions,
                             coin_sound=True)

    steam_to_tm = open_json(f'info_handler/{get_output_filename(gamerpay, steam, game, None)}')
    filter_items_info(steam_to_tm,
                      False, filter_item_func=filter_item_func, 
                      output_filename=get_output_filename(gamerpay, steam, game, 'filtered'))
    
    filtered_tm_to_steam = open_json(f'info_handler/{get_output_filename(gamerpay, steam, game, "filtered")}')
    choose_skins_for_buying(balance, 'filtered_tm_to_steam.json', [
        
    ])
    calculate_overall_info()
