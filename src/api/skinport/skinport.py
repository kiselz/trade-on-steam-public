from datetime import datetime
from typing import Literal
from bs4 import BeautifulSoup
from ..steam.enums.enums import AppIds, Currency
from ...config import get_config
from ...utils import save_json, open_json, get_last_modification_date
from urllib.parse import urlencode, quote
import cloudscraper
import requests
import httpx
import base64
import time


API_URL = 'https://api.skinport.com/v1/'

# unofficial api
MARKET_API_URL = 'https://skinport.com/api/'

MARKET_URL_FORMAT = 'https://skinport.com/{game}/market'
# for csgo
MARKET_URL = 'https://skinport.com/market'

BASE_URL = 'https://skinport.com/' 


class Skinport:
    SALE_FEE = 0.12

    def __init__(self):
        config = get_config()
        self.client_id = config['skinport']['client_id']
        self.client_secret = config['skinport']['client_secret']
        self.cookies = config['skinport']['cookies']
        self.v = config['skinport']['v']
        self.t = config['skinport']['t']

        debug_enabled = {
            'proxies': {
                "http://": "http://127.0.0.1:8080",
                "https://": "https://127.0.0.1:8080",
            },
            'verify': False,
        }
        # enable debug here
        # self.client = httpx.Client(http2=True, default_encoding='utf-8', timeout=None, **debug_enabled)
        self.client = httpx.Client(http2=True, timeout=None)

        # self.client = cloudscraper.create_scraper()
    
    @classmethod
    def get_price_with_fees(cls, price: int):
        return max(int(price * (1 - cls.SALE_FEE)), 1)

    @property
    def csrf(self):
        if not hasattr(self, '_csrf'):
            csrf = self.get_csrf()
            self._csrf = csrf
        return self._csrf
    
    def make_request(self, put_auth_header: bool = True, 
                     put_cookies: bool = False,
                     get_json: bool = True,
                     **kwargs):
        """
        General method for making requests.

        Params:
            `put_auth_header (bool)`: put authorization header or not
        """

        additional_headers = {}

        if put_auth_header:
            auth_str = f'{self.client_id}:{self.client_secret}'
            auth_bytes = auth_str.encode()
            additional_headers['Authorization'] = f'Basic {base64.b64encode(auth_bytes).decode("utf-8")}'

        if put_cookies:
            additional_headers['cookie'] = self.cookies
            # set default user-agent only in the case when it's not specified in the function parameters
            if kwargs.get('headers') is None or \
               (kwargs.get('headers') is not None and kwargs['headers'].get('user-agent') is None):
                additional_headers['user-agent'] = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'

        additional_headers['Accept-Encoding'] = 'br'
        
        if kwargs.get('headers') is not None:
            kwargs['headers'].update(additional_headers)
        else:
            kwargs['headers'] = additional_headers
        
        # print(f'kwargs: {kwargs}')
        while True:
            try:
                r = self.client.request(**kwargs)
            except Exception as e:
                print(e)
                time.sleep(10)
                continue
            
            if r.status_code == 429:
                # too many requests
                print(f'too many requests (429 status code), respone: {r.text}')
                time.sleep(120)
            elif r.status_code == 200:
                break
            else:
                js = r.json()
                print(f'status code: {r.status_code}, response: {js}')
                r.raise_for_status()

        if get_json:
            js = r.json()
            # this check doesnt work for the official documented endpoints
            # because the server might return only the array
            # if not js['success']:
            #     raise Exception(f'Response is failed, message: {js}')
            return js
        else:
            return r.text
    
    @staticmethod
    def get_market_url(game: str, hash_name: str):
        if game == 'csgo':
            base_url = MARKET_URL
        else:
            base_url = MARKET_URL_FORMAT.format(game=game)
        
        url = base_url + '?' + urlencode({'search': hash_name})
        return url

    def get_data(self):
        url = f'{MARKET_API_URL}data'
        params = {
            'v': self.v,
            't': self.t,
        }

        r = self.make_request(method='get', url=url, params=params, put_auth_header=False, put_cookies=True)
        return r

    def get_csrf(self) -> str:
        data = self.get_data()
        return data['csrf']

    def add_item_to_cart(self, sale_id: int, item_price: int):
        url = f'{MARKET_API_URL}cart/add/'
        headers = {
            'referer': 'https://skinport.com/',
            'origin': 'https://skinport.com',
            'authority': 'skinport.com',
        }
        body = {
            'sales[0][id]': sale_id,
            'sales[0][price]': item_price,
            '_csrf': self.csrf,
        }

        _ = self.make_request(method='post', url=url, data=body, headers=headers,
                              put_auth_header=False, put_cookies=True)

    def remove_item_from_cart(self, sale_id: int):
        url = f'{MARKET_API_URL}cart/remove/'
        headers = {
            'referer': 'https://skinport.com/',
            'origin': 'https://skinport.com',
            'authority': 'skinport.com',
        }
        body = {
            'item': sale_id,
            '_csrf': self.csrf,
        }

        _ = self.make_request(method='post', url=url, data=body, headers=headers,
                              put_auth_header=False, put_cookies=True)

    def buy_item(self, sale_id: int, item_price: int):
        self.add_item_to_cart(sale_id, item_price)

    def get_price_table(self, app_id: AppIds, currency: Currency, tradable: bool = True) -> dict[str, float]:
        items = self.get_items(app_id.value, currency.name, tradable)
        price_table = {}
        for item in items:
            if item['min_price'] is None:
                continue
            hash_name = item['market_hash_name']
            min_price = item['min_price'] *  100
            price_table[hash_name] = min_price
        return price_table

    def get_balance(self) -> int:
        url = f'{MARKET_API_URL}/account-holder'

        r = self.make_request(method='get', url=url, put_cookies=True)
        balance = r['result']['accountHolder']['balance']
        return balance

    def get_items(self, app_id: int, currency: str, tradable: bool):
        """
        Get all items listed on market

        Params:
            `app_id (int)`: app id of the app (730 = csgo, 570 = dota2, 252490 = rust, 440 = tf2)
            `currency (str)`: in which currency to show prices (see the list here: https://docs.skinport.com/items)
            `tradable (bool)`: to get only tradable items or not
            `use_cached (bool)`: return cached version
        """

        params = {
            'app_id': app_id,
            'currency': currency,
            'tradable': 1 if tradable else 0
        }

        url = API_URL + 'items/'

        r = self.make_request(put_auth_header=False, method='get', url=url, params=params)
        save_json(r, f'api/skinport/cache/items_{app_id}.json')
        return r
    
    def search(self, app_id: AppIds, query: str, skip: int, sort: str = None, order: str = None, lock: int = None):
        """
        Search for items on skinport \n
        Cookies are needed for this

        Params:
            `app_id (AppIds)`: self explanatory \n
            `query (str)`: search query \n
            `skip (int)`: like page  \n
            `sort (str)`: by which parameter to sort (e.g. discount)  \n
            `order (str)`: asc or desc  \n
            `lock (int)`: days of trade lock  \n

        """
        url = MARKET_API_URL + f'browse/{app_id.value}'
    
        params = {
            'search': query,
            'skip': skip,
        }
        
        if sort is not None:
            params.update({
                'sort': sort
            })
        
        if order is not None:
            params.update({
                'order': order,
            })
        
        if lock is not None:
            params.update({
                'lock': lock,
            })

        headers = {
            'referer': f'https://skinport.com/market?search={quote(query)}',
            'authority': 'skinport.com',
            'accept': 'application/json, text/plain, */*',
            # 'user-agent': 'vidauniblyatpochemyyanemogyusatsvoiuseragentsuka',
        }

        r = self.make_request(put_auth_header=False, put_cookies=True, method='get', url=url, 
                              params=params, headers=headers,)
        return r['items']

    def search_all_items(self, app_id: AppIds, hash_name: str, 
                         sort: str | None = None, 
                         order: str | None = None, 
                         lock: int | None = None):
        """
        Like search but keep iterating over pages to get all search results

        When lock is None it means that all items will be in search results - with and without tradelock
        """
        all_items = []
        for skip in range(1000001):
            items = self.search(app_id, hash_name, skip, sort, order, lock)
            if len(items) == 0:
                break
            # ensure that only items with the given hash_name are in the array
            # because skinport sometimes gives another items in search results
            items = list(filter(lambda item: item['marketHashName'] == hash_name, items))
            all_items.extend(items)

        return all_items

    def get_item_listings(self, app_id: AppIds, hash_name: str, lock: int = 0):
       search_results = self.search_all_items(app_id, hash_name, lock=lock)
       listings = []
       for listing_info in search_results:
           sale_id = listing_info['saleId']
           price = listing_info['salePrice']
           lock = listing_info['lock']
           listings.append({
               'sale_id': sale_id,
               'price': price,
               'lock': lock,
           })
       return listings

    @staticmethod
    def format_info(items_info: list):
        """
        From a list of items to a dictionary of items with hash names as keys
        """
        new_items_info = {}
        for item in items_info:
            hash_name = item['market_hash_name']
            new_items_info[hash_name] = item
        return new_items_info

    def get_sale_history(self, app_id: int, hash_names: list[str], currency: str):
        """
        Get sale statistics for all items

        Params:
            `app_id (int)`: app id of the app (730 = csgo, 570 = dota2, 252490 = rust, 440 = tf2)
            `hash_names (list[str])`: list of hash names
            `currency (str)`: in which currency to show prices (see the list here: https://docs.skinport.com/#items)
        """
        url = API_URL + 'sales/history/'

        params = {
            'app_id': app_id,
            'currency': currency,
        }
        if len(hash_names) != 0:
            params['market_hash_name'] = ','.join(hash_names)

        r = self.make_request(put_auth_header=False, method='get', url=url, params=params)
        # save_json(r, f'api/skinport/cache/sale_stats_{app_id}.json')
        return r

    def get_account_transactions(self, page: int | None = None, limit: int = 30,
                                 order: Literal['asc', 'desc'] = 'asc'): 
        if limit is not None and (limit <= 0 or limit >= 101):
            raise Exception('limit parameter should be between 1 and 100')

        url = f'{API_URL}account/transactions'
        params = {
            'page': page,
            'limit': limit,
            'order': order,
        }
        r = self.make_request(method='get', params=params, url=url)
        return r

    def get_all_transactions(self) -> list:
        all_transactions = []
        for page in range(1, 1000001):
            r = self.get_account_transactions(page, 100)
            transactions = r['data']
            if len(transactions) == 0:
                break
            all_transactions.extend(transactions)

        # see here for available options: https://docs.python.org/3/library/time.html#time.strftime
        format = '%Y-%m-%dT%H:%M:%S.%fZ'
        def transform_transaction(transaction: dict):
            transaction['created_at'] = datetime.strptime(transaction['created_at'], format)
            return transaction
        # transform timestamp string to datetime object
        all_transactions = list(map(transform_transaction, all_transactions))
        return all_transactions

    def get_buy_prices(self, app_id: AppIds, start_date: datetime, end_date: datetime) -> dict[str, int]:
        transactions = self.get_all_transactions()

        # filter to get only buy transactions
        transactions = list(filter(lambda transaction: transaction['type'] == 'purchase', transactions))
        # filter to get only transactions happened between start_date & end_date
        transactions = list(filter(lambda transaction: transaction['created_at'] >= start_date and transaction['created_at'] <= end_date, transactions))
        # # filter to get only transactions for the given app_id
        # transactions = list(filter(lambda transaction: transaction['items'][0]['appid'] == app_id.value, transactions))

        buy_prices = {}
        for transaction in transactions:
            hash_name = transaction['items'][0]['market_hash_name']
            buy_prices[hash_name] = int(float(transaction['amount']) * 100)
            return buy_prices


    def get_items_out_of_stock(self, app_id: int, currency: str):
        """
        Get items that are out of stock 

        Params:
            `app_id (int)`: app id of the app (730 = csgo, 570 = dota2, 252490 = rust, 440 = tf2)
            `currency (str)`: in which currency to show prices (see the list here: https://docs.skinport.com/#items)
            `use_cached (bool)`: return cached version
        """
        url = API_URL + 'sales/out-of-stock/'

        params = {
            'app_id': app_id,
            'currency': currency,
        }

        r = self.make_request(put_auth_header=False, method='get', url=url, params=params)
        save_json(r, f'api/skinport/info/items_out_of_stock_{app_id}.json')
        return r
