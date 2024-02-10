from ..api.tm_market.tm_market_api import TmMarketApi
from ..api.manncostore.manncostore import Manncostore
from ..api.steam.steam_api import SteamApi
from ..api.skinport.skinport import Skinport
from ..api.gamerpay.gamerpay import GamerPayMarket 
from ..googledocs.googledocs import add_trading_item
from ..algorithm.algorithm import get_items
from .utils import *
from ..db.db import Database
from pathos.multiprocessing import _ProcessPool as Pool
from typing import Literal, Callable
import time
import math
import copy
import concurrent.futures
import asyncio
import sys


BuyPlace = Literal[TmMarketApi, SteamApi, Manncostore, Skinport, GamerPayMarket]
SellPlace = Literal[SteamApi, TmMarketApi, Manncostore, Skinport]

def collect_items_info_steam(buy_place: BuyPlace, sell_place: SellPlace, 
                       game: str, 
                       steam_search_count: int,
                       workers_count: int,
                       buy_place_rate_to_rub: float = 1.,
                       sell_place_rate_to_rub: float = 1.,
                       good_item_conditions: Callable = lambda roi, buy_price: True,
                       filter_item_func: Callable = lambda item: True,
                       coin_sound: bool = False):
    """
    Collect item's information from buy and sell services
    One of them should be the Steam marketplace

    Params:
        `buy_place (BuyPlace)`: marketplace where items will be bought
        `sell_place (SellPlace)`: marketplace where items will be sold
        `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
        `steam_search_count (str)`: maximal number of items to search on steam \n
        `workers_count (str)`: max number of workers \n
        `buy_place_rate_to_rub (float)`: buy place's currency rate to rub
        `sell_place_rate_to_rub (float)`: sell place's currency rate to rub
        `good_item_conditions (function)`: function that determines whether an item is 'good' 
        `play_coin_sound (bool)`: whether to play the coin sound when a good item is found
    """ 
    if not(isinstance(buy_place, SteamApi)) and not(isinstance(sell_place, SteamApi)):
        print('One of the places should be steam')
        return
    
    if isinstance(buy_place, SteamApi) and isinstance(sell_place, SteamApi):
        print(f'ARE YOU STUPID, STEAM CANNOT BE BOTH BUY AND SELL PLACE')
        return 

    buy_place_name = buy_place.__class__.__name__
    sell_place_name = sell_place.__class__.__name__
    items_info = []
    good_items_info = []
    steam_api = buy_place if isinstance(buy_place, SteamApi) else sell_place
    game_app_id = SteamApi.get_app_id(game)
    """"""
    def process_steam_listing(steam_listing: dict):
        """
        Add following things to the steam listing: \n
        1) buy and sell places urls \n
        2) sell service daily sale rate \n
        3) buy and sell places prices \n
        """
        market_hash_name = steam_listing['hash_name']
        print(f'hash name = {market_hash_name}')

        history = sell_place.get_item_sales(game_app_id, market_hash_name)
        
        last_week_history = sell_place.filter_history(history, 'week')

        if len(last_week_history) == 0:
            print(f'No history data for {market_hash_name}')
            sell_place_daily_sale_rate = sell_place_price = 0
        else:
            sell_place_daily_sale_rate = sell_place.get_sales_per_day(last_week_history)
            sell_place_price = sell_place.get_avg_price(last_week_history) * sell_place_rate_to_rub

        sell_place_url = sell_place.__class__.get_market_url(game_app_id, market_hash_name)
        buy_place_url = buy_place.__class__.get_market_url(game_app_id, market_hash_name)


        # if steam api is a buy place, i need a different way for obtaining item listings
        # because if the program will do it through requests, steam will eventually
        # block th ip adress for some time
        if isinstance(buy_place, SteamApi):
            buy_place_item_listings = [{
                'price': steam_listing['sell_price'],
                'is_tradable_amount': math.ceil(sell_place_daily_sale_rate),
            }]
        else:
            sell_place_price = steam_listing['sell_price'] * sell_place_rate_to_rub
            buy_place_item_listings = buy_place.get_item_listings(game_app_id, market_hash_name)

        sell_place_price = sell_place.__class__.get_price_with_fee(sell_place_price)
        for listing in buy_place_item_listings:
            listing['price'] = listing['price'] * buy_place_rate_to_rub
            if listing['price'] == 0:
                listing['roi'] = 0
            else:
                listing['roi'] = ((sell_place_price - listing['price']) / listing['price']) * 100
        buy_place_price = 0 if len(buy_place_item_listings) == 0 else \
                          buy_place_item_listings[0]['price']
        item_info = {
                'market_hash_name': market_hash_name,
                'buy_place_url': buy_place_url,
                'buy_place_price': buy_place_price,
                'sell_place_url': sell_place_url,
                'sell_place_daily_sale_rate': sell_place_daily_sale_rate,
                'sell_place_price': sell_place_price,
                'buy_place_item_listings': buy_place_item_listings 
        }
        
        if coin_sound:
            played_coin_sound = False
            for listing in buy_place_item_listings:
                if good_item_conditions(item_info) and not played_coin_sound:
                    play_coin_sound()
                    played_coin_sound = True

        print_item_info(
            market_hash_name, buy_place_price, buy_place_url,
            sell_place_price, sell_place_url,
        )
        is_filtered = False
        if item_info['sell_place_price'] != 0:
            items_info.append(item_info)
            save_json(items_info, get_output_filename(buy_place, sell_place, game, None))

            if filter_item_func is not None:
                is_filtered = filter_item_info(item_info,
                            False, filter_item_func=filter_item_func) 

            if coin_sound and played_coin_sound:
                good_items_info.append(item_info)
                save_json(good_items_info, get_output_filename(buy_place, sell_place, game, 'good'))
        return is_filtered
    """"""
    page_filtered_itms_cnt = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers_count) as executor:
        for start in range(0, steam_search_count+1, 100):
            steam_listings = steam_api.search_biggest_supply_items('', start, 100, game_app_id, 5)

            if len(steam_listings['results'][0]) == 0:
                page_filtered_itms_cnt[int(start/100)] = 'WTF no listings'
                continue

            if 'pуб' not in steam_listings['results'][0]['sell_price_text']:
                print('Refresh cookie for steam!')
                return

            futures = []
            for steam_listing in steam_listings['results']:
                futures.append(executor.submit(process_steam_listing, steam_listing))
                # process_steam_listing(steam_listing)
                time.sleep(1)
            
            results = [future.result() for future in concurrent.futures.as_completed(futures)]
            page_filtered_itms_cnt[int(start/100)] = sum(results)
            save_json(page_filtered_itms_cnt, 'page_filtered_itms_cnt.json')


def scrape_hash_names():
    steam_api = SteamApi()
    db = Database()
    for start in range(10000, 30001, 100):
        steam_listings = steam_api.search_biggest_supply_items('', start, 100, 730, 5)
        for listing in steam_listings['results']:
            hash_name = listing['hash_name']
            db.add_new_hash_name(hash_name)
        time.sleep(5)


def get_items_from_mannco_to_steam(game: str, usd_to_rub_rate: float):
    """
    Get most profitable items on steam for selling on tm market
    """

    steam_api = SteamApi()
    manncostore: Manncostore = None
    game_app_id = SteamApi.get_app_id(game)
    items_info = []
    good_items_info = []
    """"""
    def process_steam_listing(steam_listing: dict, index: int):
        """
        Add following things to a steam listing: \n
        1) steam and tm market urls \n
        2) tm current supply
        3) steam average price in last week
        """
        market_hash_name = steam_listing['hash_name']
        mannco_sell_orders = manncostore.get_item_listings(game_app_id, market_hash_name, 50)

        steam_market_url = SteamApi.get_market_url(game_app_id, market_hash_name)
        mannco_market_url = Manncostore.get_market_url(game_app_id, market_hash_name)

        """is good, but it makes a lot of requests to steam resulting to an ip ban"""
        # steam_last_week_sale_info = steam_api.get_last_week_sale_info(game_app_id, market_hash_name, steam_listing['sell_price'], proxy)
        # steam_last_week_avg_price = math.ceil(SteamApi.get_seller_receive_price(steam_last_week_sale_info[2]))
        # steam_daily_sale_rate = steam_last_week_sale_info[0] / 7

        steam_price = steam_listing['sell_price']
        steam_price_with_fee = math.ceil(SteamApi.get_seller_receive_price(steam_price))

        is_good_roi = False
        for sell_order in mannco_sell_orders:
            if sell_order['price'] == 0:
                sell_order['roi'] = 0
            else:
                sell_order['price'] *= usd_to_rub_rate
                sell_order['roi'] = ((steam_price_with_fee - sell_order['price']) / sell_order['price']) * 100 
                if sell_order['roi'] >= 40 and not is_good_roi and sell_order['price'] >= 1000:
                    play_coin_sound()
                    is_good_roi = True

        item_info = {
                'market_hash_name': market_hash_name,
                'buy_service_url': mannco_market_url,
                'sell_service_url': steam_market_url,
                'sell_service_daily_sale_rate': 0,
                'sell_service_price': steam_price_with_fee,
                'item_listings': mannco_sell_orders,
        }
        mannco_lowest_price = 0 if len(mannco_sell_orders) == 0 else mannco_sell_orders[0]['price']

        print(f'[{index+start}/51000] item')
        print_item_info(
            market_hash_name, mannco_lowest_price, mannco_market_url,
            steam_price_with_fee, steam_market_url,
        )
        items_info.append(item_info)
        save_json(items_info, 'mannco_to_steam.json')
        if is_good_roi and mannco_sell_orders[0]['price'] >= 1000:
            good_items_info.append(item_info) 
            save_json(good_items_info, 'good_mannco_to_steam.json')
    """"""

    game_app_id = SteamApi.get_app_id(game) 
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        with Manncostore() as manncostore_copy:
            manncostore = manncostore_copy
            
            for start in range(0, 51001, 100):
                steam_listings = steam_api.search('', start, 100, game_app_id, 5)
            
                if 'pуб' not in steam_listings['results'][0]['sell_price_text']:
                    print('Refresh cookie for steam!')
                    return
                
                futures = []
                for index, steam_listing in enumerate(steam_listings['results']):
                    futures.append(executor.submit(process_steam_listing, steam_listing, index))
                results = [future.result() for future in concurrent.futures.as_completed(futures)]
            
def set_tm_market_info(items_info, game: str, output_filename: str):
    """
    Set tm market info (price, sell rate, url) for items_info with `item_listings` field and save it

    Params:
        items_info: (str | list): path to items info or items_info itself \n
        game (str): name of the game (csgo, dota2) \n
        output_filename (str): name of the output file \n
    """
    if type(items_info) is str:
        items_info = open_json(items_info)
    elif type(items_info) is not list:
        print('Expecting path to items info or items info itself')
        return
    
    new_items_info = []
    tm_market = TmMarketApi()
    db = Database()


    """"""
    def process_item(item: dict):
        market_hash_name = item['market_hash_name']
        new_items_info.append(item)
        
        tm_market_price = db.get_tm_avg_price(market_hash_name)
        history = db.get_tm_sell_history(market_hash_name)
        history = tm_market.filter_history(history, 'week')
        tm_daily_sale_rate = tm_market.get_sales_per_day(history)

        # tm_last_sales = tm_market.get_item_last_50_sales(game, market_hash_name)
        # tm_sell_orders = tm_market.get_item_sell_orders(game, market_hash_name)
        # if type(tm_last_sales['data']) is list and len(tm_last_sales['data']) == 0:
        #     tm_daily_sale_rate = 0
        #     tm_market_price = 0
        # else:
        #     tm_daily_sale_rate = tm_market.get_sales_per_day(tm_last_sales['data'][market_hash_name]['history'])            
        #     tm_market_price = tm_last_sales['data'][market_hash_name]['average'] * 100

        tm_item_url = TmMarketApi.get_market_url(game, market_hash_name)

        item['sell_service_daily_sale_rate'] = tm_daily_sale_rate
        item['sell_service_price'] = tm_market_price * 0.95
        item['sell_service_url'] = tm_item_url

    """"""
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        futures = []
        for item in items_info:
            process_item(item)
            # futures.append(executor.submit(process_item, item))
        # results = [future.result() for future in concurrent.futures.as_completed(futures)]
    save_json(new_items_info, output_filename)
    
        

def set_steam_info(items_info, app_id, output_filename: str):
    """
    Set steam info for items_info.json with `item_listings` field

    Params:
        output_filename (str): name of the output file
    """

    if type(items_info) is str:
        items_info = open_json(items_info)
    elif type(items_info) is not list:
        print('Expecting path to items info or items info itself')
        return
    
    steam_api = SteamApi()
    db = Database()
    for item in items_info:
        hash_name = item['market_hash_name']

        steam_item_url = SteamApi.get_market_url(app_id, hash_name)
        item['sell_service_url'] = steam_item_url
        
        steam_info = db.get_steam_market_info(hash_name)
        if steam_info is None:
            # steam_listings = None
            # while True:
            #     steam_listings = steam_api.search(item['market_hash_name'], 0, 100, app_id, 3)
            #     if steam_listings['total_count'] > 0:
            #         break
            #     else:
            #         time.sleep(2)
            
            # if '€' not in steam_listings['results'][0]['sell_price_text']:
            #     print('Refresh steam cookie for euro currency')
            #     break
            # steam_last_week_sale_info = steam_api.get_last_week_sale_info(app_id, item['market_hash_name'], steam_listings['results'][0]['sell_price'], None)
            # last_week_sales = steam_last_week_sale_info[0]
            # last_week_avg_price = SteamApi.get_seller_receive_price(steam_last_week_sale_info[2])
            # curr_price = SteamApi.get_seller_receive_price(steam_listings['results'][0]['sell_price'])
            continue
        else:
            last_week_avg_price, last_week_sales, steam_url = steam_info[1], steam_info[2], steam_info[3]
            curr_price = sys.maxsize
            last_week_avg_price = SteamApi.get_seller_receive_price(last_week_avg_price)

        item['sell_service_daily_sale_rate'] = last_week_sales / 7
        item['sell_service_price'] = min(curr_price, last_week_avg_price)

    save_json(items_info, output_filename)

def calculate_overall_info():
    items_info = open_json('buy_info.json')

    buy_info = {
        'total_price': 0,
        'total_sell_price_with_fees': 0,
        'roi': 0,
        'total_items': 0
    }

    for item in items_info:
        for option in item['options']:
            buy_info['total_price'] += option['buy_price'] * option['buy_amount']
            buy_info['total_sell_price_with_fees'] += option['sell_price'] * option['buy_amount']
            buy_info['total_items'] += option['buy_amount']
    if buy_info['total_price'] == 0:
        buy_info['roi'] = 0
    else:
        buy_info['roi'] = ((buy_info['total_sell_price_with_fees'] - buy_info['total_price']) / buy_info['total_price']) * 100
    print(buy_info)


def choose_skins_for_buying(balance: int, items_info_file_path: str, 
                            black_list_hash_names: list = None):
    """
    Based on items_info.json choose what skins to buy for max profit \n
    Trading scheme: 1st service (buying) -> 2nd service (selling) \n
    TODO: make items_info more general

    Params:
        balance (int): maximum buying sum (in kopeiki for now) \n
        items_info_file_path (str): path to items_info file \n
        black_list_hash_names (list): list of market_hash_names that should not be bought \n

    
    item_prices: item's prices on the 1st service
    item_worthness: item's prices on the 2nd service
    item_amount: amount of each item
    """
    items_info = open_json(items_info_file_path)

    market_hash_names = []
    item_prices = []
    item_worthness = []
    item_amount = []
    for item in items_info:
        if not item.get('good_prices') or len(item['good_prices']) == 0:
            continue
        
        if item['market_hash_name'] in black_list_hash_names:
            continue

        for option in item['good_prices']:
            if option['amount'] > 0:
                market_hash_names.append(item['market_hash_name'])
                item_prices.append(int(option['price']))
                item_amount.append(option['amount'])
                # i need to make items_info more general
                item_worthness.append(item['sell_service_price'])
    
    bought_items = get_items(item_prices, item_worthness, item_amount, balance)

    buy_info = []
    last_hash_name = ''
    for index, buy_amount in bought_items:
        market_hash_name = market_hash_names[index]
        buy_price = item_prices[index]
        sell_price = item_worthness[index]
        roi = ((sell_price - buy_price) / buy_price) * 100
        
        if buy_amount == 0:
            continue

        if last_hash_name != market_hash_name:
            buy_info.append({
                'market_hash_name': market_hash_name,
                'options': [],
            })
        
        buy_info[-1]['options'].append({
            'buy_price': buy_price,
            'sell_price': sell_price,
            'buy_amount': buy_amount,
            'roi': roi,
        })

        last_hash_name = market_hash_name

    save_json(buy_info, 'buy_info.json')


def iterate_buy_info():
    buy_info = open_json('buy_info.json')
    
    hash_to_info = {}
    items_info = open_json('filtered_gamerpay_to_tm.json')
    for info in items_info:
        hash_to_info[info['market_hash_name']] = info
    
    for info in buy_info:
        hash_name = info["market_hash_name"]
        print(f'Current skin: {hash_name}')
        print(f'Buy price: {info["options"][0]["buy_price"]}')
        print(f'ROI: {info["options"][0]["roi"]:2f}%')
        print(f'Buy service link: {hash_to_info[hash_name]["gamerpay_link"]}')
        print(f'Sell service link: {hash_to_info[hash_name]["sell_service_url"]}')
        print('\n')
        data = input("Please enter the following data: <quantity> <avg_buy_price> <sell_price>: ")
        print('---------------------')
        
        data = data.split()
        quantity, avg_buy_price, sell_price = int(data[0]), data[1], data[2]
        if quantity == 0:
            continue
        
        platform = 'csgo'
        
        buy_service_name = 'gamerpay'
        buy_service_url = hash_to_info[hash_name]["gamerpay_link"]

        sell_service_name = 'tm market'
        sell_service_url = hash_to_info[hash_name]["sell_service_url"]
        sell_price_with_fees = float(sell_price) * 0.95

        # 
        add_trading_item(
            hash_name, avg_buy_price, sell_price, sell_price_with_fees, quantity, platform,
            buy_service_name, buy_service_url, sell_service_name, sell_service_url
        )


def filter_item_info(item_info: dict, remove_stickers_and_graffiti: bool,
                     min_roi: int = None, max_roi: int = None,
                     min_price: int = None, max_price: int = None,
                     min_daily_sale_rate: int = None,
                     filter_item_func: Callable = None) -> bool:
    """
    Filter item info (with 2nd service info)

    Params:
        item_info (dict): item_info \n
        remove_stickers_and_graffiti (bool): whether remove sticker and graffiti from items_info or not \n
        min_roi (int): minimal roi in percentages \n
        max_roi (int): maximal roi in percentages \n
        min_price (int): minimal price of an item IN KOPEIKI \n
        max_price (int): maximal price of an item IN KOPEIKI \n
        min_daily_sale_rate (int): minimum daily sale rate on 2nd service
        filter_item_func (function): filter function 
    """
    bad_market_hash_names = ['Graffiti', 'Sticker']
    hash_name = item_info['market_hash_name']

    if item_info.get('sell_place_price') is None:
        print(f'Sell place price missing: {item_info["market_hash_name"]}')
        return False

    # stickers and graffiti check
    if remove_stickers_and_graffiti and any(
        [x in item_info['market_hash_name'] for x in bad_market_hash_names]):
        # it's sticker or graffiti
        return False
    
    if filter_item_func is not None:
        return filter_item_func(item_info)

    # daily sale rate check
    if item_info.get('sell_place_daily_sale_rate') is not None and min_daily_sale_rate is not None:
        if item_info['sell_place_daily_sale_rate'] < min_daily_sale_rate:
            # print(f'Bad daily sale rate {hash_name}')
            return False

    for listing in item_info['buy_place_item_listings']:
        if listing['price'] is None:
            continue
        
        # listing['price_converted'] = listing['price'] * EUR_TO_RUB_RATE
        # price = listing['price_converted']
        price = listing['price']
        
        sell_service_price = item_info['sell_place_price']

        # price check
        if price < min_price or price > max_price:
            # print(f'Bad price {hash_name}')
            continue

        roi = ((sell_service_price - price) / price) * 100

        # roi check
        if roi >= min_roi and roi <= max_roi:
            item_info['good_prices'] = []
            item_info['good_prices'].append(
                {
                    'price': price,
                    'roi': roi,
                    'amount': listing['amount']
                }
            )
        else:
            # print(f'Bad roi: {hash_name}')
            pass
    
    if item_info.get('good_prices') is not None:
        return True
    else:
        return False

def filter_items_info(items_info, remove_stickers_and_graffiti: bool,
                      min_roi: int = None, max_roi: int = None,
                      min_price: int = None, max_price: int = None,
                      output_filename: str = None,
                      min_daily_sale_rate: int = None,
                      filter_item_func: Callable = None):
    """
    Filter items info (with 2nd service info)

    Params:
        items_info (str | list): path to items_info.json or the list itself \n
        remove_stickers_and_graffiti (bool): whether remove sticker and graffiti from items_info or not \n
        min_roi (int): minimal roi in percentages \n
        max_roi (int): maximal roi in percentages \n
        min_price (int): minimal price of an item IN KOPEIKI \n
        max_price (int): maximal price of an item IN KOPEIKI \n
        output_filename (str): name of the output file
        min_daily_sale_rate (int): minimum daily sale rate of items
        filter_item_func (function): filter function 
    """
    if type(items_info) is str:
        items_info = open_json(items_info)
    elif type(items_info) is not list:
        print('Expecting path to items_info or items_info itself')
        return
    
    
    items_info_copy = []
    for item in items_info:
        if item.get('good_prices') is not None:
            del item['good_prices']
        
        is_good = filter_item_info(
            item, remove_stickers_and_graffiti,
            min_roi, max_roi,
            min_price, max_price,
            min_daily_sale_rate,
            filter_item_func
        )
        if is_good:
            items_info_copy.append(item)
        
        del item['item_listings']
    save_json(items_info_copy, output_filename)