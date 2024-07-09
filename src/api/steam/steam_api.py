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
from .steam_session import get_cookies 
from ...proxies_handler import ProxiesHandler
from .enums import Currency, AppIds

# turn off warnings when debugging
requests.packages.urllib3.disable_warnings()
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
    def __init__(self, nickname: str = 'chatthong', browser: Browser = None):
        config = get_config()
        self.nickname = nickname

        self.session = requests.session()
        self.session.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
        }
        self.refresh_cookie()

        self.browser = browser

        self.api_key = config['steam-api']['api_key']

        self.proxies_handler = ProxiesHandler()
        self.proxy = self.proxies_handler.get_current_proxy()

    def make_request(self, get_json=True, too_much_requests_pause_sec: int = 3, 
                     use_proxy: bool = False, enable_debug: bool = False,
                     *options, **kwargs):
        """
        General function for making request. It just sets headers.

        Params:
            get_json (bool): get json as return or plain text \n
            The rest is the same as by the `requests.request` function \n
        
        Returns:
            JSON if `get_json` is true, plain text otherwise
        """

        if enable_debug and use_proxy:
            raise Exception('Only 1 option (enable_deubg, use_proxy) should be true, but not both at the same time')

        debug_enabled = {
            "proxies": {
                "http": "http://127.0.0.1:8080/",
                "https": "https://127.0.0.1:8080/",
            },
            "verify": False,
        }

        # turn on/off debug here
        #kwargs.update(debug_enabled)
        
        if enable_debug:
            kwargs.update(debug_enabled)

        if use_proxy:
            kwargs['proxies'] = self.proxy
                
        try_count = 0
        while True:
            try:
                r = self.session.request(allow_redirects=False, *options, **kwargs)
                try_count += 1
            except ConnectionError as e:
                print(e)
                time.sleep(3)
                continue
            
            if r.status_code == 200:
                break
            elif r.status_code == 302:
                # manually handle redirect as requests package can't do this
                location_url = r.headers['Location']
                # note: wrong implementation when several cookies are sent back
                if r.headers.get('Set-Cookie'):
                    cookie = r.headers['Set-Cookie'].split(';')[0]
                    self.session.headers['Cookie'] += f'; {cookie}'
                kwargs['url'] = location_url
                r = self.session.request(allow_redirects=False, *options, **kwargs)
                continue
            elif r.status_code == 429:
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
                if try_count >= 15:
                    #print(f'Too much requests to steam, waiting 600 sec')
                    #time.sleep(600)
                    #try_count = 0
                    #continue
                    raise Exception('Too much requests to steam')
                print(f'Too much requests to steam, waiting {pause_sec} sec')
                time.sleep(pause_sec)
                #"""
            else:
                print(f'Response returned {r.status_code} status code. Don\'t know what to do')
                break
        
        if get_json:
            return r.json()
        else:
            return r.text
    
    def refresh_cookie(self):
        self.cookies = get_cookies(self.nickname).replace(',', '; ')
        self.session.headers['Cookie'] = self.cookies

        splitted_cookies = self.cookies.split(';')
        session_id_cookie = list(filter(lambda cookie: 'sessionid' in cookie, splitted_cookies))[0]
        session_id_val = session_id_cookie.split('=')[1]
        self.session_id = session_id_val 

        steam_login_secure_cookie = list(filter(lambda cookie: 'steamLoginSecure' in cookie, splitted_cookies))[0]
        steam_user_id = steam_login_secure_cookie.split('=')[1].split('%7C%7C')[0]
        self.steam_user_id = steam_user_id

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
    
    def get_price_table(self, app_id: int) -> dict[str, int]:
        """
        Get a dictionary with a hash name as a key and a current market price as a value
        """
        
        # getting amount of listed items
        url = STEAM_MARKET_BASE_URL + f'search/?appid={app_id}'
        html = self.make_request(url=url, method='get', get_json=False, too_much_requests_pause_sec=10, use_proxy=False)
        soup = bs(html, 'html.parser')
        total_results_str = soup.select_one('span#searchResults_total').text.replace(',', '')
        total_results = int(int(total_results_str) / 100) * 100

        steam_prices = {}
        # NOTE: I NEED EXACT AMOUNT OF PAGES!!!!! OTHERWISE IT WILL STUCK FOREVER IN WHILE LOOP
        for search_count in range(0, total_results, 100):
            print(f'[{search_count}/{total_results}]')
            
            while True:
                try:
                    search_results = self.search_biggest_supply_items('', search_count, 100, app_id, 5)
                except Exception as e:
                    print(e)
                    print('too much requesets to steam, waiting 60 secs')
                    time.sleep(60)
                    continue

                if len(search_results['results']) == 0:
                    print('no listings, trying again...')
                    time.sleep(2)
                    continue

                if 'pуб' not in search_results['results'][0]['sell_price_text']:
                    print('refreshing cookies')
                    self.refresh_cookie()
                    continue

                break
            
            for listing_index, results in enumerate(search_results['results']):
                hash_name = results['hash_name']
                steam_prices[hash_name] = results['sell_price']
                print(f'[{search_count+listing_index}/{total_results}] Added price info of {hash_name}')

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

    def get_sale_history(self, app_id: int, hash_name: str):
        """
        Get sales history
        """

        url = SteamApi.get_market_url(app_id, hash_name)
        sale_history = None
        item_nameid = None
        rg_wallet_info = None
        while True:
            html = self.make_request(get_json=False, method='get', url=url, use_proxy=False, too_much_requests_pause_sec=10)
            soup = bs(html, 'html.parser')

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

                """
                if 'rgWalletInfo' in (str(script.string)):
                    m = re.search(rg_wallet_info_regex, script.string)
                    rg_wallet_info = json.loads(m.group(1))
                """

                if sale_history and item_nameid:
                    break

            if sale_history is None or item_nameid is None:
                time.sleep(3)
            else:
                break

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
        sale_history = self.get_sale_history(app_id, market_hash_name)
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
        sale_history = self.get_sale_history(app_id, market_hash_name)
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
 
        # calculating last day avg price
        total_count = 0
        total_value = 0
        last_day_avg_price = 0 
        for sale in last_day_sales:
            total_count += int(sale[2])
            total_value += int(sale[1] * 100) * int(sale[2])
        last_day_avg_price = 0 if total_count == 0 else total_value / total_count
        sale_info['last_day_sales_count'] = total_count

        sale_info['last_month_avg_price'] = last_month_avg_price
        sale_info['last_week_avg_price'] = last_week_avg_price
        sale_info['last_day_avg_price'] = last_day_avg_price

        return sale_info



    def get_price_history(self, app_id: int, hash_name: str, price_suffix: str = 'руб'):
        """
        Get price history for a given item and app id. \n
        Basically the same as `get_sale_info` but this method uses another api. \n
        Cookies are needed for that method.
        """
        url = STEAM_MARKET_BASE_URL + 'pricehistory/'

        params = {
                'appid': app_id,
                'market_hash_name': hash_name
        }

        r = self.make_request(url=url, method='get', params=params, too_much_requests_pause_sec=10, use_proxy=False)
        if not r['success']:
            raise Exception(f'Could not get a price history for {hash_name}. Reponse: {r}')

        if price_suffix in r['price_suffix']:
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

    def get_price_overview(self, app_id: int, hash_name: str, currency: Currency = Currency.RUB):
        url = STEAM_MARKET_BASE_URL + 'priceoverview/'

        params = {
                'appid': app_id,
                'market_hash_name': hash_name,
                'currency': currency.value,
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

    def sell_item(self, app_id: int, context_id: str, asset_id: str, amount: int, price: int):
        """
        Sell item on marketplace

        Params:
            `app_id (int)`: appid \n
            `context_id (str)`: contextid (usually comes with assetid) \n
            `asset_id (str)`: assetid of the item to sale \n
            `amount (int)`: amount of item to sell
            `price (int)`: price which sellere receives in kopeki or cents (i.e. with fees)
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
        Note: doesn't work yet if there are several pages of buy orders
        """
        r = self.get_my_listings()

        soup = bs(r['results_html'], 'html.parser')
        sell_listing_divs = soup.select('div[id^="mylisting"]')
        
        sell_listings = []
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
        data = {
            'sessionid': self.session_id,
        }
        r =  self.make_request(url=url, method='post', data=data)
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
    
    def get_user_inventory(self, app_id: int, context_id: int, format_response: bool = True):
        """
        Get user's inventory
        """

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
        class_id_to_hash_name = {}
        for key, entry in r['rgInventory'].items():
            class_id = entry['classid']
            if not class_id_to_hash_name.get(class_id):
                asset_info = self.get_asset_class_info(app_id, [class_id])
                market_hash_name = asset_info['result'][class_id]['market_hash_name']
                class_id_to_hash_name[class_id] = market_hash_name
            
            market_hash_name = class_id_to_hash_name[class_id]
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

        r = self.make_request(method='get', url=URL, headers=headers, params=params, too_much_requests_pause_sec=60)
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

