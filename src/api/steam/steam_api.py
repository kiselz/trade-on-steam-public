import requests
import re
import math
import concurrent.futures
import time
import os
import json
from datetime import datetime, timedelta
from bs4 import BeautifulSoup as bs
from urllib.parse import quote
from ...config import get_config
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
        
        r = requests.request(*options, **kwargs)
        while r.status_code == 429:
            time.sleep(3)
            r = requests.request(*options, **kwargs)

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
        else:
            return -1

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

        print(current_sell_price)
        
        # filter to get only last week sales
        last_week_sales = list(filter(
            lambda sale: 
                datetime.strptime(sale[0], '%b %d %Y %H: +0').timestamp() >= week_ago_date.timestamp() and \
                current_sell_price * 3 >= sale[1] * 100,
            sale_history
        ))
        week_sale_info = [0, 0, 0]
        for sale in last_week_sales:
            week_sale_info[0] += int(sale[2])
            week_sale_info[1] += int(sale[1] * 100) * int(sale[2])
        week_sale_info[2] = week_sale_info[1] / week_sale_info[0]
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
    
    def search(self, query: str, start: int, count: int, app_id: int, currency: int):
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