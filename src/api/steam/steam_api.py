import requests
import re
import math
import concurrent.futures
import time
import os
import json
from requests.exceptions import ConnectionError
from datetime import datetime, timedelta
from bs4 import BeautifulSoup as bs
from urllib.parse import quote
from ...config import get_config
from typing import Literal
from ...browser.browser import Browser
from ...browser.async_browser import AsyncBrowser
from playwright.sync_api import TimeoutError
from playwright.sync_api import Error



STEAM_BASE_URL = 'https://steamcommunity.com/'
STEAM_MARKET_BASE_URL = STEAM_BASE_URL + 'market/'
STEAM_LISTINGS_BASE_URL = STEAM_MARKET_BASE_URL + 'listings/'
STEAM_INVENTORY_BASE_URL = STEAM_BASE_URL + 'inventory/'

ERROR_MSG_SELECTOR = '.market_listing_table_message'
LISTING_IMG_SELECTOR = '.market_listing_largeimage'

CSFLOAT_INSPECT_HOST = 'localhost'
CSFLOAT_INSPECT_PORT = '80'


class SteamApi:
    def __init__(self, browser: Browser = None):
        config = get_config()
        self.cookies = config['steam-api']['cookies']
        self.session_id = config['steam-api']['sessionid']
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
            "Cookie": self.cookies,
        }
        self.browser = browser
    
    def make_request(self, get_json=True, *options, **kwargs):
        """
        General function for making request. It just sets headers.

        Params:
            get_json (bool): get json as return or plain text \n
            The rest is the same as by the `requests.request` function \n
        
        Returns:
            JSON if `get_json` is true, plain text otherwise
        """
        additional_pararms = {
            "headers": self.headers,
        }
        debug_enabled = {
            "proxies": {
                "http": "http://127.0.0.1:8080/",
                "https": "https://127.0.0.1:8080/",
            },
            "verify": False,
        }

        if kwargs.get('headers'):
            kwargs['headers'].update(additional_pararms['headers'])
        else:
            kwargs.update(additional_pararms)
        
        # kwargs.update(debug_enabled)
                
        while True:
            try:
                r = requests.request(*options, **kwargs)
            except ConnectionError:
                time.sleep(3)
                continue
            
            if r.status_code == 200:
                break
            time.sleep(3)
        
        if get_json:
            return r.json()
        else:
            return r.text
    
    @staticmethod
    def get_app_id(game: str) -> int:
        """
        Based on the game's name get app id

        Params:
            `game (str)`: name of the game (csgo, dota2)
        
        Returns:
            `app_id (int)`: app id of the game
        """
        if game == 'csgo':
            return 730
        elif game == 'dota2':
            return 570
        elif game == 'rust':
            return 252490
        elif game == 'tf2':
            return 440
        else:
            return -1
    
    @staticmethod
    def get_game(app_id: int) -> str:
        if app_id == 730:
            return 'csgo'
        elif app_id == 570:
            return 'dota2'
        elif app_id == 252490:
            return 'rust'
        elif app_id == 440:
            return 'tf'
        else:
            print(f'Not supported {app_id}')
            return ''

    @staticmethod
    def get_market_url(app_id: int, market_hash_name: str) -> str:
        """
        Get steam market url for given item

        Params:
            `app_id (int)`: app id (730 = csgo, ) \n
            `market_hash_name (str)`: name of the item \n
        
        Returns:
            `url (str)`: steam market url
        """

        url = f'{STEAM_LISTINGS_BASE_URL}{app_id}/{quote(market_hash_name)}'
        return url
    
    def get_item_sales(self, app_id: int, hash_name: str):
        # steam_last_week_sale_info = steam_api.get_last_week_sale_info(game_app_id, market_hash_name, steam_listing['sell_price'], proxy)
        # steam_last_week_avg_price = math.ceil(SteamApi.get_seller_receive_price(steam_last_week_sale_info[2]))
        # steam_daily_sale_rate = steam_last_week_sale_info[0] / 7

        return [] 
    
    def filter_history(self, history_data: list, filter_type: Literal['week', 'month', 'year', 'timestamp'],
                       start_ts: int = None, end_ts: int = None):
        if filter_type != 'timestamp':
            raise NotImplementedError('Steam filter history works currently only for timestamp')
        
        filtered_history = list(filter(
            lambda sale: 
                datetime.strptime(sale[0], '%b %d %Y %H: +0').timestamp() >= start_ts and \
                datetime.strptime(sale[0], '%b %d %Y %H: +0').timestamp() <= end_ts,
            history_data 
        ))
        return filtered_history

    def get_last_week_sale_info(self, app_id: int, market_hash_name: str, current_sell_price: int, proxy):
        """
        Get volume and average price of sales in last week

        Params:
            market_hash_name (str): market hash name \n
            current_sell_price (int): current sell price (needed to avoid high peaks) \n
            proxy (str): temporary
        
        Returns:
            week_sale_info: (list) – [sale_volume, total_price, avg_price]
        """
        url = SteamApi.get_market_url(app_id, market_hash_name)
        sale_history = None
        while True:
            if proxy:
                proxies = {
                    'http': proxy,
                    'https': proxy,
                }
            else:
                proxies = {}
            
            html = self.make_request(get_json=False, method='get', url=url, proxies=proxies)
            soup = bs(html, 'html.parser')

            scripts = soup.find_all('script')
            sale_history_regex = r"var line1=(.+);"
            for script in scripts:
                if 'var line1' in str(script.string):
                    m = re.search(sale_history_regex, script.string)
                    sale_history = m.group(1)
                    break
            
            if sale_history is None:
                time.sleep(3)
            else:
                break

        sale_history = json.loads(sale_history)
        current_date = datetime.now()
        week_ago_date = current_date - timedelta(days=7)

        # filter to get only last week sales
        last_week_sales = list(filter(
            lambda sale: 
                datetime.strptime(sale[0], '%b %d %Y %H: +0').timestamp() >= week_ago_date.timestamp() and \
                (current_sell_price * 3 >= sale[1] * 100),
            sale_history
        ))
        week_sale_info = [0, 0, 0, last_week_sales, sale_history]
        for sale in last_week_sales:
            week_sale_info[0] += int(sale[2])
            week_sale_info[1] += int(sale[1] * 100) * int(sale[2])
        week_sale_info[2] = 0 if week_sale_info[0] == 0 else week_sale_info[1] / week_sale_info[0]
        return week_sale_info


    def sell_item(self, app_id: int, context_id: str, asset_id: str, amount: int, price: int):
        """
        Sell item on marketplace

        Params:
            `app_id (int)`: appid \n
            `context_id (str)`: contextid (usually comes with assetid) \n
            `asset_id (str)`: assetid of the item to sale \n
            `amount (int)`: amount of item to sell
            `price (int)`: price which buyer pays in kopeki or cents (i.e. with fees)
        """
        url = STEAM_MARKET_BASE_URL + 'sellitem/'

        data = {
            'sessionid': self.session_id,
            'appid': app_id,
            'contextid': context_id,
            'assetid': asset_id,
            'amount': amount,
            'price': price,
        }
        headers = {
            'Origin': 'https://steamcommunity.com',
            'Referer': 'https://steamcommunity.com/id/thewantedz/inventory'
        }
        r = self.make_request(method='post', url=url, data=data, headers=headers)
        print(r)
    
    def buy_item(self, app_id: int, hash_name: str, listing_id: str, 
                 price_without_fee: int, fee: int, currency: int):
        """
        Buy an item from market. Session id is needed for the method.

        Params:
            `hash_name (str)`: market hash name
            `listing_id (str)`: listing id (can be found with the method `self.search_item_listings`) \n
            `price_without_fee: (int)`: price without fee (in kopecks, cents) \n
            `fee (int)`: fee (in kopecks, cents) \n
            `currency (int)`: id of the currency (see here: https://stackoverflow.com/a/65653682) \n
        """
        url = STEAM_MARKET_BASE_URL + f'buylisting/{listing_id}'

        data = {
            'sessionid': self.session_id,
            'currency': currency,
            'subtotal': price_without_fee,
            'fee': fee,
            'total': price_without_fee + fee,
            'quantity': 1,
            'billing_state': '',  # ??
            'save_my_address': 0, # ??
        }

        item_market_url = SteamApi.get_market_url(app_id, hash_name)
        headers = {
            'Origin': 'https://steamcommunity.com',
            'Referer': item_market_url,
        }
        r = self.make_request(method='post', url=url, data=data, headers=headers)
        return r

    def get_item_float(self, inspect_link: str):
        """
        Get item's float. This method uses csfloat inspect server

        Params:
            `inspect_link (str)`: link for inspecting an item
        """
        CSFLOAT_INSPECT_URL = f'http://{CSFLOAT_INSPECT_HOST}:{CSFLOAT_INSPECT_PORT}'
        try:
            r = requests.get(url=CSFLOAT_INSPECT_URL)
        except ConnectionError as e:
            print('Start csfloat inspect server.')
            return
        
        params = {
            'url': inspect_link,
        }
        r = requests.get(url=CSFLOAT_INSPECT_URL, params=params).json()
        return r['iteminfo']['floatvalue']
    
    def get_user_inventory(self, steam_user_id: str, app_id: int):
        """
        Get user's inventory
        """

        url = f'{STEAM_INVENTORY_BASE_URL}{steam_user_id}/{app_id}/2'
        params = {
            'l': 'english',
            'count': 2000
        }

        r = self.make_request(method='get', url=url, params=params)
        return r

    def search_cheapest_items(self, start: int, count: int, app_id: int, currency: int) -> dict:
        """
        Search for items by price (in ascending order)

        Params:
            start (int): from which item's number to start \n
            count: (int): how many to show \n
            app_id: (int): id of steam app \n
            currency (int): id of the currency (see here: https://stackoverflow.com/a/65653682)
        
        Returns:
            item_listings (dict): list of the items starting at `start` counting `count` items sorted in asc order by price 
        """
        
        URL = 'https://steamcommunity.com/market/search/render/'

        # if cookie is present, no neeed in currency
        params = {
            "start": start,
            "count": count,
            "search_descriptions": 0,
            "sort_column": "price",
            "sort_dir": "asc",
            "appid": app_id,
            "norender": 1,
            "currency": currency
        }

        r = self.make_request(method='get', url=URL, params=params)
        return r
    
    def search_biggest_supply_items(self, query: str, start: int, count: int, app_id: int, currency: int):
        """
        Search for items with biggest supply (in descending order, from biggest supply to lowest)

        Params:
            query (str): search query \n
            start (int): from which item's number to start \n
            count: (int): how many to show \n
            app_id: (int): id of steam app \n
            currency (int): id of the currency (see here: https://stackoverflow.com/a/65653682)
        """

        URL = 'https://steamcommunity.com/market/search/render/'

        # if cookie is present, no neeed in currency
        params = {
            "start": start,
            "count": count,
            "search_descriptions": 0,
            "sort_column": "quantity",
            "sort_dir": "desc",
            "appid": app_id,
            "norender": 1,
            "currency": currency,
            "query": query,
        }

        r = self.make_request(method='get', url=URL, params=params)
        return r
    
    def search_item_listings(self, hash_name: str, query: str, start: int, count: int,
                             country: str, currency: int):
        """
        Search in the item's listings

        Params:
            hash_name (str): market hash name \n
            query (str): ?? leave it blank \n
            start (int): from which item's number to start \n
            count: (int): how many to show (max is 100) \n
            country: (str): country ('RU', ???) \n
            currency (int): id of the currency (see here: https://stackoverflow.com/a/65653682)
        """
        url = SteamApi.get_market_url(730, hash_name) + '/render/'

        params = {
            'query': query,
            'start': start,
            'count': count,
            'country': country,
            'currency': currency,
        }

        r = self.make_request(method='get', url=url, params=params)
        return r

    def search(self, query: str, start: int, count: int, app_id: int, currency: int):
        """
        Search for items 
        Params:
            query (str): search query \n
            start (int): from which item's number to start \n
            count: (int): how many to show \n
            app_id: (int): id of steam app \n
            currency (int): id of the currency (see here: https://stackoverflow.com/a/65653682)
        """

        URL = 'https://steamcommunity.com/market/search/render/'

        # if cookie is present, no neeed in currency
        params = {
            "start": start,
            "count": count,
            "search_descriptions": 0,
            "appid": app_id,
            "norender": 1,
            "currency": currency,
            "query": query,
        }

        r = self.make_request(method='get', url=URL, params=params)
        return r

    def get_item_nameid(self, app_id: int, market_hash_name: str):
        """
        Get item_nameid of the item

        Params:
            app_id (int): id of steam app \n
            market_hash_name (str): name of the item \n
        
        Returns:
            item_nameid (int): item_nameid of the item
        """

        URL = f'https://steamcommunity.com/market/listings/{app_id}/{market_hash_name}'

        page = self.make_request(get_json=False, method='get', url=URL)
        soup = bs(page, 'html.parser')

        scripts = soup.find_all('script')
        item_nameid = None
        re_pattern = r"Market_LoadOrderSpread\(\s+(\d+)\s+\)"
        for script in scripts:
            if 'Market_LoadOrderSpread' in (str(script.string)):
                m = re.search(re_pattern, script.string)
                item_nameid = int(m.group(1))
                # splitted = script.string.split(';')
                # command = splitted[-3].strip() # ItemActivityTicker.Start( 176371633 )
                # item_nameid = int(command[command.index('(')+1:command.index(')')].strip())
                break
        return item_nameid
    
    def get_item_listings(self, app_id: int, hash_name: str):
        """
        Get item's listing

        Params:
            `app_id (int)`: app id
            `hash_name (str)`: hash name
        """
        search_results = self.search_item_listings(hash_name, '', 0, 100, 'RU', 5)
        listings = []
        last_price = -1 
        for _, listing in search_results['listinginfo'].items():
            buy_price = listing['price'] + listing['fee']
            if buy_price != last_price:
                last_price = buy_price
                listings.append(
                    {
                        'price': buy_price,
                        'is_tradable_amount': 1,
                    }
                )
            else:
                listings[-1]['is_tradable_amount'] += 1
        return listings

    def get_item_orders_histogram(self, country: str, language: str, currency: int, item_nameid: int, two_factor: int = 0) -> dict:
        """
        Get item orders histogram

        Params:
            `country (str)`: country of the market \n
            `language (str)`: display language (useless for api, used only on frontend) \n
            `currency (int)`: id of the currency (see here: https://stackoverflow.com/a/65653682) \n
            `item_nameid (int)`: item_nameid of the item \n
            `two_factor (int)`: two_factor ? \n
        
        Returns:
            `histogram (dict)`: buy and sell orders on steam
        """
        URL = f'https://steamcommunity.com/market/itemordershistogram'
        params = {
            'country': country,
            'language': language,
            'currency': currency,
            'item_nameid': item_nameid,
            'two_factor': two_factor,
        }

        r = self.make_request(method='get', url=URL, params=params)
        return r
    

    @staticmethod
    def get_price_with_fee(price: int):
        return SteamApi.get_seller_receive_price(price)

    @staticmethod
    def get_seller_receive_price(listing_price: int):
        """
        Calculate what seller gets when listing an item

        Params:
            listing_price (int): sell price
        """
        return math.ceil(listing_price / 1.15)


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