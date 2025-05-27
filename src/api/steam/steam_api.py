from traceback import print_exc
import requests
import re
import math
import concurrent.futures
import time
import os
import json
import httpx
from requests.exceptions import ConnectionError, ReadTimeout, Timeout
from datetime import datetime, timedelta
from bs4 import BeautifulSoup as bs
from urllib.parse import quote
from ...config import get_config
from typing import Literal, Optional, Tuple
from ...browser.browser import Browser
from ...browser.async_browser import AsyncBrowser
from playwright.sync_api import TimeoutError
from playwright.sync_api import Error
from .steam_session import get_cookies, get_cookies_exp_date
from ...proxies_handler import ProxiesHandler
from .enums import Currency, AppIds
from .exceptions import TooMuchRequestsException
from json.decoder import JSONDecodeError


STEAM_BASE_URL = 'https://steamcommunity.com/'
STEAM_MARKET_BASE_URL = STEAM_BASE_URL + 'market/'
STEAM_LISTINGS_BASE_URL = STEAM_MARKET_BASE_URL + 'listings/'
STEAM_INVENTORY_BASE_URL = STEAM_BASE_URL + 'inventory/'
STEAM_PROFILE_BASE_URL = STEAM_BASE_URL + 'profiles/'
STEAM_API_BASE_URL = 'http://api.steampowered.com/'

ERROR_MSG_SELECTOR = '.market_listing_table_message'
LISTING_IMG_SELECTOR = '.market_listing_largeimage'

CSFLOAT_INSPECT_HOST = 'localhost'
CSFLOAT_INSPECT_PORT = '80'


class SteamApi:
    def __init__(self, nickname: str = 'chatthong', refresh_cookies: bool = True,
                 use_proxy_handler: bool = False, proxy_url: Optional[str] = None, 
                 force_refresh_cookies: bool = False,
                 raise_request_exception: bool = False,
                 request_timeout: int = 130): 
        config = get_config()
        self.nickname = nickname

        self.headers = {
           "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
       }

        self.api_key = config['steam-api']['api_key']

        self.proxy = None
        proxies_dict = {}
        if use_proxy_handler:
            if proxy_url is not None:
                self.proxy = proxy_url
            else:
                self.proxies_handler = ProxiesHandler()
                self.proxy = self.proxies_handler.get_current_proxy()
            proxies_dict['proxies'] = self.proxy

        self.client = httpx.Client(headers=self.headers, **proxies_dict)
        self.raise_request_exception = raise_request_exception
        self.request_timeout = request_timeout
        debug_enabled = {
            'proxies': {
                "http://": "http://127.0.0.1:8080",
                "https://": "https://127.0.0.1:8080",
            },
            'verify': False,
        }
        # enable debug here
        # self.client = httpx.Client(headers=self.headers, **debug_enabled)

        if refresh_cookies:
            self.refresh_cookie(force_refresh_cookies)

    def make_request(self, get_json=True, too_much_requests_pause_sec: int = 3, 
                     too_much_requests_try_count: int = 5,
                     *options, **kwargs):
        """
        General function for making request. It just sets headers.

        Params:
            get_json (bool): get json as return or plain text \n
            The rest is the same as by the `requests.request` function \n
        
        Returns:
            JSON if `get_json` is true, plain text otherwise
        """
        curr_date = datetime.now()
        cookies_exp_date = get_cookies_exp_date(self.cookie_jar)
        if cookies_exp_date <= curr_date:
            self.refresh_cookie()

        try_count = 0
        while True:
            try:
                r = self.client.request(*options, **kwargs, timeout=self.request_timeout, follow_redirects=True)
                try_count += 1
            except (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError) as e:
                if self.raise_request_exception:
                    raise e
                time.sleep(3)
                continue
            
            if r.status_code == 200:
                break
            elif r.status_code == 302:
                # manually handle redirect as requests package can't do this
                # location_url = r.headers['Location']
                # if r.headers.get('Set-Cookie'):
                #     cookies_dict = {}
                #     cookies_dict['xui'] = 'pizda'
                #     merged_cookies = self.client._merge_cookies(cookies_dict)
                #     print(f'merged cookies: {merged_cookies}')
                #     print(f'self cookies: {self.cookies}')
                #     self.client.cookies = merged_cookies
                # kwargs['url'] = location_url
                # r = self.client.request(*options, **kwargs, timeout=130)
                continue
            elif r.status_code == 429:
                # with open('steam_resp.html', 'w') as file:
                #     file.write(r.text)
                """
                if try_count >= 5 and use_proxy:
                    print('Changing a proxy server')
                    self.proxy = self.proxies_handler.get_next_proxy()
                    kwargs['proxies'] = self.proxy
                    try_count = 0
                    continue
                """
                #"""
                pause_sec = too_much_requests_pause_sec
                if try_count >= too_much_requests_try_count:
                    # print(f'Too much requests to steam, waiting 600 sec')
                    # time.sleep(600)
                    # try_count = 0
                    # continue
                    raise TooMuchRequestsException('Too much requests to steam')
                print(f'Too much requests to steam, waiting {pause_sec} sec')
                time.sleep(pause_sec)
                #"""
            elif r.status_code == 502 or r.status_code == 500:
                pause_sec = too_much_requests_pause_sec
                if try_count >= 5:
                    #print(f'Too much requests to steam, waiting 600 sec')
                    #time.sleep(600)
                    #try_count = 0
                    #continue
                    raise Exception('50x status code error')
                print(f'50x status code error')
                time.sleep(pause_sec)
            else:
                print(f'Response returned {r.status_code} status code. Don\'t know what to do')
                return
        
        if get_json:
            return r.json()
        else:
            return r.text

    def set_new_proxies(self):
        self.proxy = self.proxies_handler.get_next_proxy()
        self.client = httpx.Client(headers=self.headers, proxies=self.proxy, cookies=self.cookie_jar)

    def refresh_cookie(self, force: bool = False):
        self.cookie_jar = get_cookies(self.nickname, force)
        self.client.cookies = self.cookie_jar

        cookies = list(iter(self.cookie_jar))
        session_id_cookie = list(filter(lambda cookie: cookie.name == 'sessionid', cookies))[0]
        session_id_val = session_id_cookie.value
        self.session_id = session_id_val 

        steam_login_secure_cookie = list(filter(lambda cookie: cookie.name == 'steamLoginSecure', cookies))[0]
        steam_user_id = steam_login_secure_cookie.value.split('%7C%7C')[0]
        access_token = steam_login_secure_cookie.value.split('%7C%7C')[1]
        self.steam_user_id = steam_user_id
        self.access_token = access_token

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
            return 'tf2'
        else:
            print(f'Not supported app id {app_id}')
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
    
    def get_price_table(self, app_id: int, total_skin_count: int | None = None) -> dict[str, int]:
        """
        Get a dictionary with a hash name as a key and a current market price as a value
        """
        
        # getting amount of listed items
        if not total_skin_count:
            url = STEAM_MARKET_BASE_URL + f'search/?appid={app_id}'
            html = self.make_request(url=url, method='get', get_json=False, too_much_requests_pause_sec=10)
            soup = bs(html, 'html.parser')
            total_results_str = soup.select_one('span#searchResults_total').text.replace(',', '')
            total_skin_count = int(int(total_results_str) / 100) * 100

        steam_prices = {}
        # NOTE: I NEED EXACT AMOUNT OF PAGES!!!!! (or less than actual) 
        # OTHERWISE IT WILL STUCK FOREVER IN WHILE LOOP
        for search_count in range(0, total_skin_count, 100):
            print(f'[{search_count}/{total_skin_count}]')
            
            try_count = 0
            while True:
                try:
                    search_results = self.search_biggest_supply_items('', search_count, 100, app_id, 5)
                    try_count += 1
                except JSONDecodeError:
                    search_results = None
                    break
                except Exception as e:
                    print_exc()
                    print('too much requesets to steam, waiting 60 secs')
                    time.sleep(60)
                    continue

                if len(search_results['results']) == 0:
                    if try_count == 5:
                        break

                    print('no listings, trying again...')
                    time.sleep(2)
                    continue

                if 'руб' not in search_results['results'][0]['sell_price_text']:
                    print('refreshing cookies')
                    self.refresh_cookie(force=True)
                    continue

                break
            
            if search_results is None:
                continue

            for listing_index, results in enumerate(search_results['results']):
                hash_name = results['hash_name']
                steam_prices[hash_name] = results['sell_price']
                print(f'[{search_count+listing_index}/{total_skin_count}] Added price info of {hash_name}')
            
        return steam_prices 

    def get_webapi_token(self):
        url = 'https://steamcommunity.com/pointssummary/ajaxgetasyncconfig'


        r = self.make_request(url=url, method='get')
        return r['data']['webapi_token']

    def get_item_sales(self, app_id: int, hash_name: str):
        # steam_last_week_sale_info = steam_api.get_last_week_sale_info(game_app_id, market_hash_name, steam_listing['sell_price'], proxy)
        # steam_last_week_avg_price = math.ceil(SteamApi.get_seller_receive_price(steam_last_week_sale_info[2]))
        # steam_daily_sale_rate = steam_last_week_sale_info[0] / 7

        return [] 
    
    def filter_history(self, history_data: list, filter_type: Literal['day', 'week', 'month', 'year', 'timestamp'],
                       start_ts: int = None, end_ts: int = None):

        if filter_type == 'timestamp' and (start_ts is None or end_ts is None):
            raise Exception('start_ts and end_ts should not be none')


        if filter_type != 'timestamp':
            end_date = datetime.now()
            end_ts = end_date.timestamp()

            if filter_type == 'day':
                start_date = end_date - timedelta(days=1)
            elif filter_type == 'week':
                start_date = end_date - timedelta(days=7)
            elif filter_type == 'month':
                start_date = end_date - timedelta(days=30)
            elif filter_type == 'year':
                start_date = end_date - timedelta(days=365)
            else:
                raise Exception('filter type should be equal to "day", "week", "month", "year" or "timestamp"') 

            start_ts = start_date.timestamp()
       
        filtered_history = list(filter(
            lambda sale: 
                datetime.strptime(sale[0], '%b %d %Y %H: +0').timestamp() >= start_ts and \
                datetime.strptime(sale[0], '%b %d %Y %H: +0').timestamp() <= end_ts,
            history_data 
        ))
        return filtered_history

    # TODO: its just fucking stupid to have 2 same method, refactor it some day...
    @classmethod
    def static_filter_history(cls, history_data: list, filter_type: Literal['day', 'week', 'month', 'year', 'timestamp'],
                       start_ts: int = None, end_ts: int = None):

        if filter_type == 'timestamp' and (start_ts is None or end_ts is None):
            raise Exception('start_ts and end_ts should not be none')


        if filter_type != 'timestamp':
            end_date = datetime.now()
            end_ts = end_date.timestamp()

            if filter_type == 'day':
                start_date = end_date - timedelta(days=1)
            elif filter_type == 'week':
                start_date = end_date - timedelta(days=7)
            elif filter_type == 'month':
                start_date = end_date - timedelta(days=30)
            elif filter_type == 'year':
                start_date = end_date - timedelta(days=365)
            else:
                raise Exception('filter type should be equal to "day", "week", "month", "year" or "timestamp"') 

            start_ts = start_date.timestamp()
       
        filtered_history = list(filter(
            lambda sale: 
                datetime.strptime(sale[0], '%b %d %Y %H: +0').timestamp() >= start_ts and \
                datetime.strptime(sale[0], '%b %d %Y %H: +0').timestamp() <= end_ts,
            history_data 
        ))
        return filtered_history

    def get_sale_history(self, app_id: int, hash_name: str, currency: Currency | None = Currency.RUB):
        """
        Get sales history
        """

        url = SteamApi.get_market_url(app_id, hash_name)
        sale_history = []
        item_nameid = None
        rg_wallet_info = None

        while True:
            html = self.make_request(get_json=False, method='get', url=url,
                                     too_much_requests_pause_sec=10)
            soup = bs(html, 'html.parser')

            with open('item_page.html', 'w') as file:
                file.write(html)

            table_message = soup.select_one('div.market_listing_table_message')
            if table_message is not None:
                text = table_message.text.strip()
                # the item is actually not marketable
                if text == 'There are no listings for this item.':
                    return [], None

            scripts = soup.find_all('script')
            sale_history_regex = r"var line1=(.+);"
            item_nameid_regex = r"Market_LoadOrderSpread\(\s+(\d+)\s+\)"
            rg_wallet_info_regex = r"var g_rgWalletInfo = (.+);"

            for script in scripts:
                if 'var line1' in str(script.string):
                    m = re.search(sale_history_regex, script.string)
                    sale_history = json.loads(m.group(1))

                if 'Market_LoadOrderSpread' in (str(script.string)):
                    m = re.search(item_nameid_regex, script.string)
                    item_nameid = int(m.group(1))

                if 'var g_rgWalletInfo' in str(script.string):
                    m = re.search(rg_wallet_info_regex, script.string)
                    rg_wallet_info = json.loads(m.group(1))

                if sale_history and item_nameid:
                    break

            if sale_history is None and item_nameid is None:
                time.sleep(3)
            else:
                break

        if currency is not None:
            if rg_wallet_info is None:
                raise Exception('did not manage to retrieve rg wallet info, cookies are invalid')
            elif rg_wallet_info['wallet_currency'] != currency.value:
                raise Exception(f'wrong currency, expected {currency.value} ({currency.name}), got {rg_wallet_info["wallet_currency"]}')

        return sale_history, item_nameid 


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
        sale_history = self.get_sale_history(app_id, market_hash_name)[0]
        last_week_sales = self.filter_history(sale_history, 'week') 
        # 0 - how many items were sold
        # 1 – overall price for all items that were sold
        # 2 – average price last week
        # 3 - sales happend last week
        # 4 - sale history
        week_sale_info = [0, 0, 0, last_week_sales, sale_history]
        for sale in last_week_sales:
            week_sale_info[0] += int(sale[2])
            week_sale_info[1] += int(sale[1] * 100) * int(sale[2])
        week_sale_info[2] = 0 if week_sale_info[0] == 0 else week_sale_info[1] / week_sale_info[0]
        return week_sale_info

    def get_last_month_sale_info(self, app_id: int, market_hash_name: str):
        """
        Get volume and average price of sales in last month 

        Params:
            market_hash_name (str): market hash name \n
            current_sell_price (int): current sell price (needed to avoid high peaks) \n
        
        Returns:
            week_sale_info: (list) – [sale_volume, total_price, avg_price]
        """
        sale_history = self.get_sale_history(app_id, market_hash_name)[0]
        last_month_sales = self.filter_history(sale_history, 'month') 

        # 0 - how many items were sold
        # 1 – overall price for all items that were sold
        # 2 – average price last month
        # 3 - sales happend last month 
        # 4 - sale history
        month_sale_info = [0, 0, 0, last_month_sales, sale_history]
        for sale in last_month_sales:
            month_sale_info[0] += int(sale[2])
            month_sale_info[1] += int(sale[1] * 100) * int(sale[2])
        month_sale_info[2] = 0 if month_sale_info[0] == 0 else month_sale_info[1] / month_sale_info[0]
        return month_sale_info
    
    def calculate_avg_price(self, sales: list) -> tuple[float, int]:
        """
        Calculatae avg price and total sales count for the given sales
        """
        total_count = 0
        total_value = 0
        avg_price = 0 
        for sale in sales:
            total_count += int(sale[2])
            total_value += int(sale[1] * 100) * int(sale[2])
        avg_price = 0 if total_count == 0 else total_value / total_count
        return avg_price, total_count

    @classmethod
    def static_calculate_avg_price(cls, sales: list) -> tuple[float, int]:
        """
        Calculatae avg price and total sales count for the given sales
        """
        total_count = 0
        total_value = 0
        avg_price = 0 
        for sale in sales:
            total_count += int(sale[2])
            total_value += int(sale[1] * 100) * int(sale[2])
        avg_price = 0 if total_count == 0 else total_value / total_count
        return avg_price, total_count

    def get_sale_info(self, app_id: int, hash_name: str):
        sale_history, item_nameid = self.get_sale_history(app_id, hash_name)
        last_day_sales = self.filter_history(sale_history, 'day') 
        last_month_sales = self.filter_history(sale_history, 'month') 
        last_week_sales = self.filter_history(sale_history, 'week') 

        sale_info = {
                #'rg_wallet_info': rg_wallet_info,
                'item_nameid': item_nameid,
                'history': sale_history,
                'last_day_sales': last_day_sales,
                'last_month_sales': last_month_sales,
                'last_week_sales': last_week_sales,
        }
        # calculating last month avg price
        last_month_avg_price, sale_info['last_month_sales_count'] = self.calculate_avg_price(last_month_sales)

        # calculating last week avg price
        last_week_avg_price, sale_info['last_week_sales_count'] = self.calculate_avg_price(last_week_sales)
 
        # calculating last day avg price
        last_day_avg_price, sale_info['last_day_sales_count'] = self.calculate_avg_price(last_day_sales)

        sale_info['last_month_avg_price'] = last_month_avg_price
        sale_info['last_week_avg_price'] = last_week_avg_price
        sale_info['last_day_avg_price'] = last_day_avg_price

        return sale_info


    def get_price_history(self, app_id: int, hash_name: str, price_suffix: str = 'руб'):
        """
        Get price history for a given item and app id. \n
        Basically the same as `get_sale_info` but this method uses another api. \n
        Cookies are needed for that method. \n
        """
        url = STEAM_MARKET_BASE_URL + 'pricehistory/'

        params = {
                'appid': app_id,
                'market_hash_name': hash_name
        }

        r = self.make_request(url=url, method='get', params=params, too_much_requests_pause_sec=10)
        if r is None:
            return {}

        if not r['success']:
            raise Exception(f'Could not get a price history for {hash_name}. Reponse: {r}')

        if price_suffix not in r['price_suffix']:
            raise Exception(f'Got price in {r["price_suffix"]}, but expected in {price_suffix}')

        price_history = r['prices']
        last_month_sales = self.filter_history(price_history, 'month') 
        last_week_sales = self.filter_history(price_history, 'week') 

        sale_info = {
                'history': price_history,
                'last_month_sales': last_month_sales,
                'last_week_sales': last_week_sales,
        }
        # calculating last month avg price
        total_count = 0
        total_value = 0
        last_month_avg_price = 0 
        for sale in last_month_sales:
            total_count += int(sale[2])
            total_value += int(sale[1] * 100) * int(sale[2])
        last_month_avg_price = 0 if total_count == 0 else total_value / total_count
        sale_info['last_month_sales_count'] = total_count

        # calculating last week avg price
        total_count = 0
        total_value = 0
        last_week_avg_price = 0 
        for sale in last_week_sales:
            total_count += int(sale[2])
            total_value += int(sale[1] * 100) * int(sale[2])
        last_week_avg_price = 0 if total_count == 0 else total_value / total_count
        sale_info['last_week_sales_count'] = total_count
 
        sale_info['last_month_avg_price'] = last_month_avg_price
        sale_info['last_week_avg_price'] = last_week_avg_price
        return sale_info

    def get_price_overview(self, app_id: int, hash_name: str, currency: Currency = Currency.RUB,
                           country: str = 'RU'):
        url = STEAM_MARKET_BASE_URL + 'priceoverview/'

        params = {
                'appid': app_id,
                'market_hash_name': hash_name,
                'currency': currency.value,
                'country': country,
        }

        r = self.make_request(url=url, method='get', params=params)
        if not r['success']:
            raise Exception(f'Could not get a price overview for {hash_name}. Reponse: {r}')

        return r

    def get_asset_prices(self, app_id: int, language: str = 'en', currency: str = 'RUB'):
        """
        See here for more info: https://wiki.teamfortress.com/wiki/WebAPI/GetAssetPrices
        """
        url = STEAM_API_BASE_URL + 'ISteamEconomy/GetAssetPrices/v0001/'

        params = {
            'key': self.api_key,
            'appid': app_id,
            'language': language,
            'currency': currency,
        }

        r = self.make_request(url=url, method='get', params=params)
        return r

    def get_asset_class_info(self, app_id: int, class_ids: list, language: str= 'en',
                             instance_ids: list = []):
        """
        See here for more info: https://wiki.teamfortress.com/wiki/WebAPI/GetAssetClassInfo
        """
        if len(instance_ids) != 0 and len(class_ids) != len(instance_ids):
            raise Exception('The length of instance ids and class ids should be equal')

        url = STEAM_API_BASE_URL + 'ISteamEconomy/GetAssetClassInfo/v0001/'

        params = {
            'key': self.api_key,
            'appid': app_id,
            'language': language,
            'class_count': len(class_ids),
        }

        for index, class_id in enumerate(class_ids):
            params[f'classid{index}'] = class_id

        for index, instance_id in enumerate(instance_ids):
            params[f'instanceid{index}'] = instance_id

        r = self.make_request(url=url, method='get', params=params)
        return r

    def get_item_release_date(self, app_id: AppIds, hash_name: str, sale_history: Optional[list] = None) -> datetime:
        if sale_history is None:
            sale_info = self.get_sale_info(app_id.value, hash_name)
            sale_history = sale_info['history']

        first_sale_date = sale_history[0][0]
        first_sale_datetime = datetime.strptime(first_sale_date, '%b %d %Y %H: +0')
        return first_sale_datetime

    def sell_item(self, app_id: int, context_id: int, asset_id: int, amount: int, price: int):
        """
        Sell item on marketplace

        Params:
            `app_id (int)`: appid \n
            `context_id (str)`: contextid (usually comes with assetid) \n
            `asset_id (str)`: assetid of the item to sale \n
            `amount (int)`: amount of items to sell (always 1????) \n
            `price (int)`: price which seller receives in kopeki or cents (that is price with fees) \n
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
        return r
    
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

    def scrape_in_game_items(self, app_id: AppIds, currency: str = 'RUB', 
                             remove_non_marketable: bool = True):
        """
        Scrape buyable in game items for the given app_id

        Params:
            `app_id (AppIds)`: app id enum
            `currency (str)`: price currency
            `remove_non_marketable (bool)`: return only marketable items (doesnt work for cs2)
        """
        items = []
        in_game_items = self.get_asset_prices(app_id.value, currency=currency)
        # print(f'in game items: {in_game_items}')
        for asset in in_game_items['result']['assets']:
            # i want price in hundrenths
            asset_price = asset['prices'][currency] / 100
            asset_def_index = asset['class'][0]['value']
            asset_classid = asset['classid']
            
            # if asset_def_index in parsed_items_id:
            #     print(f'item_id: {asset_def_index} already parsed')
            #     continue
            
            if asset_price == 0:
                print(f'skip the the item with item_id: {asset_def_index} - the price is 0')
                continue
            
            asset_class_info = self.get_asset_class_info(app_id.value, [asset_classid])
            if asset_class_info['result'][asset_classid].get('market_hash_name') is None:
                print(f'no "market_hash_name" key in asset class info (classid = {asset_classid})')
                continue
            market_hash_name = asset_class_info['result'][asset_classid]['market_hash_name']
            is_marketable = int(asset_class_info['result'][asset_classid]['marketable'])

            # marketable field doesnt work for cs2 items (but it does for at least dota2 items)
            # i dont know why, ask gaben
            if remove_non_marketable and not is_marketable and app_id != AppIds.CSGO:
                print(f'item_id: {asset_def_index} is not marketable')
                continue
                
            items.append({
                'item_id': asset_def_index,
                'class_id': asset_classid,
                'price': asset_price,
                'hash_name': market_hash_name
            })
            print(f'item_id: {asset_def_index}, market name: {market_hash_name}, price: {asset_price}')
        return items

    def buy_in_game_item(self, app_id: AppIds, item_id: int, count: int,
                         expected_price_per_item: Optional[int] = None):
        """
        Expected price per item should be in cents, kopecks (1/100th of a currency)
        """
        url = f'https://store.steampowered.com/buyitem/{app_id.value}/{item_id}/{count}'

        html = self.make_request(method='get', url=url, get_json=False)

        soup = bs(html, 'html.parser')
        transaction_id_input = soup.select_one('input[name="transaction_id"]')
        transaction_id = transaction_id_input.get('value')
        returnurl_input = soup.select_one('input[name="returnurl"]')
        return_url = returnurl_input.get('value')

        if expected_price_per_item is not None:
            price_divs = soup.select('div.approvetxn_lineitem_price')
            # the first one is the column name, the second one the div with the price
            price_div = price_divs[1]
            price = int(price_div.text.split()[0]) * 100
            price /= count
            
            if price != expected_price_per_item:
                raise Exception(f'Expected price for the item {item_id} from {app_id.name} game is {expected_price_per_item}, \
                                but the actual price is {price}')

        self.authorize_transaction(transaction_id, return_url)
        # self.cancel_transaction(transaction_id, return_url)


    def approve_transaction(self, transaction_id: str, return_url: str, approve_value: int):
        """
        Approve value = 0: cancel the transaction
        Approve value = 1: authorize the transaction

        All others values lead to undefined behaviour (i didnt test them)
        """
        url = 'https://checkout.steampowered.com/checkout/approvetxnsubmit'
        body = {
            'transaction_id': transaction_id,
            'sessionid': self.session_id,
            'returnurl': return_url,
            'approved': approve_value,
        }

        _ = self.make_request(method='post', url=url, data=body, get_json=False)

    def authorize_transaction(self, transaction_id: str, return_url: str):
        self.approve_transaction(transaction_id, return_url, 1)

    def cancel_transaction(self, transaction_id: str, return_url: str):
        self.approve_transaction(transaction_id, return_url, 0)

    def create_buy_order(self, app_id: AppIds, market_hash_name: str, currency: Currency, price_per_item: int,
                         quantity: int):
        """
        Create a buy order for the given item
        """

        url = STEAM_MARKET_BASE_URL + 'createbuyorder/'
        headers = {
            'Referer': SteamApi.get_market_url(app_id.value, market_hash_name)
        }
        data = {
            'sessionid': self.session_id,
            'currency': currency.value,
            'appid': app_id.value,
            'market_hash_name': market_hash_name,
            'price_total': price_per_item * quantity,
            'quantity': quantity,
            'billing_state': '',
            'save_my_address': 0,
        }
        r = self.make_request(url=url, method='post', data=data, headers=headers)
        return r
    
    def get_my_listings(self, start: int = 0, count: int = 100):
        url = STEAM_MARKET_BASE_URL + f'mylistings?start={start}&count={count}'
        headers = {
            'Referer': STEAM_MARKET_BASE_URL,
        }

        r = self.make_request(url=url, method='get', headers=headers)
        return r
        
    def get_my_buy_orders(self) -> list[dict]:
        """
        Note: doesn't work yet if there are several pages of buy orders
        """
        r = self.get_my_listings()

        soup = bs(r['results_html'], 'html.parser')
        buy_order_divs = soup.select('div[id^="mybuyorder"]')

        buy_orders = []
        for buy_order_div in buy_order_divs:
            id_ = buy_order_div.get('id').split('_')[1]
            hash_name = buy_order_div.select_one('a.market_listing_item_name_link').text
            # price is in cents, kopekcs, etc
            price_str = buy_order_div.select('span.market_listing_price')[0].text.strip().split('\n')[1].strip().replace(',', '.')
            price = int(float(price_str.split(' ')[0]) * 100)
            quantity = int(buy_order_div.select('span.market_listing_price')[1].text)

            buy_orders.append({
                'hash_name': hash_name,
                'price': price,
                'quantity': quantity,
                'id': id_,
            })
        return buy_orders

    def get_my_sell_listings(self) -> list[dict]:
        """
        Note: doesn't work yet if there are several pages of sell orders
        """
        sell_listings = []

        for offset in range(0, 100001, 100):
            r = self.get_my_listings(offset)

            soup = bs(r['results_html'], 'html.parser')
            sell_listing_divs = soup.select('div[id^="mylisting"]')
            
            if len(sell_listing_divs) == 0:
                break

            for sell_listing_div in sell_listing_divs:
                id_ = sell_listing_div.get('id').split('_')[1]
                hash_name = sell_listing_div.select_one('a.market_listing_item_name_link').text
                price_str = sell_listing_div.select_one('span.market_listing_price').select_one('span').select_one('span').text
                price = int(float(price_str.split(' ')[0].replace(',', '.')) * 100)
                sell_listings.append({
                    'hash_name': hash_name,
                    'price': price,
                    'quantity': 1,
                    'id': id_,
                })
        return sell_listings
 
    def cancel_buy_order(self, app_id: int, hash_name: str, order_id: int):
        url = STEAM_MARKET_BASE_URL + 'cancelbuyorder/'
        
        headers = {
            'Referer': SteamApi.get_market_url(app_id, hash_name)
        }

        data = {
            'sessionid': self.session_id,
            'buy_orderid': order_id
        }

        r = self.make_request(url=url, method='post', data=data, headers=headers)
        return r

    def remove_listing(self, listing_id: str):
        url = STEAM_MARKET_BASE_URL + f'removelisting/{listing_id}'
        headers = {
            'Referer': STEAM_MARKET_BASE_URL,
        }
        data = {
            'sessionid': self.session_id,
        }
        r =  self.make_request(url=url, method='post', headers=headers, data=data)
        return r

    def get_balance(self) -> int:
        """
        Get current balance on steam in cents, kopecks
        """
        url = 'https://steamcommunity.com/id/rawreligionz/'
        html = self.make_request(url=url, method='get', get_json=False)
        soup = bs(html, 'html.parser')

        balance_div = soup.find('div', id='header_wallet_ctn')

        balance = int(float(balance_div.text.strip().split(' ')[0].replace(',', '.')) * 100)
        return balance

    def get_trade_url(self) -> str:
        """
        Get trade url
        """
        url = 'https://steamcommunity.com/id/rawreligionz/tradeoffers/privacy'
        html = self.make_request(url=url, method='get', get_json=False)
        soup = bs(html, 'html.parser')

        trade_url_input = soup.find('input', id='trade_offer_access_url')
        trade_url = trade_url_input.get('value')
        return trade_url
    
    def get_partner_and_token(self) -> Tuple[str, str]:
        """
        Get partner and token ids
        """
        trade_url = self.get_trade_url()

        parnter = trade_url[trade_url.index('=')+1:trade_url.index('&')]
        token = trade_url[trade_url.rindex('=')+1:]
        return partner, token

    def get_item_float(self, inspect_link: str) -> float:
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
    
    def get_user_inventory(self, app_id: int, context_id: int, format_response: bool = True,
                           filter_options: dict[str, bool] = {}) -> dict:
        """
        Get user's inventory

        filter_options = {
                'marketable': true | false,
                'tradable': true | false
        }
        If no filter options are given, output all items (non-marketable and marketable, non-tradable and tradable)

        """
        if filter_options.get('marketable'):
            assert(type(filter_options['marketable']) is bool)
        if filter_options.get('tradable'):
            assert(type(filter_options['tradalbe']) is bool)

        url = f'{STEAM_PROFILE_BASE_URL}{self.steam_user_id}/inventory/json/{app_id}/{context_id}/'
        params = {
            'l': 'english',
        }

        r = self.make_request(method='get', url=url, params=params)
        if not r['success']:
            print(r)
            raise Exception('Couldn\'t get user\'s inventory')

        if not format_response: 
            return r

        inventory = {
                'app_id': app_id,
                'context_id': context_id,
        }
        item_descriptions = r['rgDescriptions']
        for key, entry in r['rgInventory'].items():
            class_id = entry['classid']
            instance_id = entry['instanceid']

            item_description = item_descriptions[f'{class_id}_{instance_id}']

            market_hash_name = item_description['market_hash_name']
            marketable = item_description['marketable']
            tradable = item_description['tradable']

            if filter_options.get('marketable') and bool(marketable) != filter_options['marketable']:
                continue

            if filter_options.get('tradable') and bool(tradable) != filter_options['tradable']:
                continue

            if not inventory.get(market_hash_name):
                inventory[market_hash_name] = {
                        'amount': int(entry['amount']),
                        'ids': [entry['id']]
                }
            else:
                inventory[market_hash_name]['amount'] += 1
                inventory[market_hash_name]['ids'].append(entry['id'])
        return inventory 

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

        r = self.make_request(method='get', url=URL, params=params, too_much_requests_pause_sec=10)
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
        while not r['success']:
            time.sleep(5)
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

    def get_item_orders_histogram(self, country: str, language: str, currency: Currency, item_nameid: int, 
                                  app_id: AppIds, hash_name: str, two_factor: int = 0) -> dict:
        """
        Get item orders histogram

        Params:
            `country (str)`: country of the market \n
            `language (str)`: display language (useless for api, used only on frontend) \n
            `currency (Currency)`: id of the currency (see here: https://stackoverflow.com/a/65653682) \n
            `item_nameid (int)`: item_nameid of the item \n
            `two_factor (int)`: two_factor ? \n
        
        Returns:
            `histogram (dict)`: buy and sell orders on steam
        """
        URL = f'https://steamcommunity.com/market/itemordershistogram'
        headers = {
            'Referer': SteamApi.get_market_url(app_id.value, hash_name)
        }
        params = {
            'country': country,
            'language': language,
            'currency': currency.value,
            'item_nameid': item_nameid,
            'two_factor': two_factor,
        }

        try_count = 0
        while True:
            r = self.make_request(method='get', url=URL, headers=headers, params=params, too_much_requests_pause_sec=60)
            if isinstance(r, dict) and r.get('highest_buy_order') is not None:
                return r
            elif try_count >= 5:
                return {}
            else:
                try_count += 1
                time.sleep(10)
    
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

