from ...config import get_config
from ...utils import save_json, open_json, get_last_modification_date
from urllib.parse import urlencode, quote
import cloudscraper
import base64
import httpx
import time


API_URL = 'https://api.skinport.com/v1/'

# unofficial api
MARKET_API_URL = 'https://skinport.com/api/'

MARKET_URL_FORMAT = 'https://skinport.com/{game}/market'
# for csgo
MARKET_URL = 'https://skinport.com/market'


class Skinport:
    def __init__(self):
        config = get_config()
        self.client_id = config['skinport']['client_id']
        self.client_secret = config['skinport']['client_secret']
        self.cookies = config['skinport']['cookies']

        debug_enabled = {
            'proxies': {
                "http://": "http://127.0.0.1:8080",
                "https://": "https://127.0.0.1:8080",
            },
            'verify': False,
        }
        # enable debug here
        # self.client = httpx.Client(http2=True, default_encoding='utf-8', timeout=None, **debug_enabled)

        self.scraper = cloudscraper.create_scraper()
        # self.client = httpx.Client(http2=True, timeout=None)

    
    def make_request(self, put_auth_header: bool = True, **kwargs):
        """
        General method for making requests.

        Params:
            `put_auth_header (bool)`: put authorization header or not
        """

        additional_headers = {
            'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36'
        }

        if put_auth_header:
            auth_str = f'{self.client_id}:{self.client_secret}'
            auth_bytes = auth_str.encode()
            additional_headers['Authorization'] = f'Basic {base64.b64encode(auth_bytes)}'
        
        if kwargs.get('headers') is not None:
            kwargs['headers'].update(additional_headers)
        else:
            kwargs['headers'] = additional_headers
        
        while True:
            try:
                r = self.scraper.request(**kwargs)
                print(f'respone: {r.text}')
            except Exception as e:
                print(e)
                time.sleep(10)
                continue
            
            if r.status_code == 429:
                # too many requests
                time.sleep(10)
            elif r.status_code == 200:
                break
            else:
                r.raise_for_status()

        return r.json()
    
    @staticmethod
    def get_market_url(game: str, hash_name: str):
        if game == 'csgo':
            base_url = MARKET_URL
        else:
            base_url = MARKET_URL_FORMAT.format(game=game)
        
        url = base_url + '?' + urlencode({'search': hash_name})
        return url

    def get_items(self, app_id: int, currency: str, tradable: bool, use_cached: bool):
        """
        Get all items listed on market

        Params:
            `app_id (int)`: app id of the app (730 = csgo, 570 = dota2, 252490 = rust, 440 = tf2)
            `currency (str)`: in which currency to show prices (see the list here: https://docs.skinport.com/#items)
            `tradable (bool)`: to get only tradable items or not
            `use_cached (bool)`: return cached version
        """

        if use_cached:
            try:
                last_modif_date = get_last_modification_date(f'src/api/skinport/cache/items_{app_id}.json')
                print(f'Last modification of items: {last_modif_date}')
                items = open_json(f'api/skinport/cache/items_{app_id}.json')
                # items = Skinport.format_info(items)
                return items
            except Exception as e:
                print('There is no such cached version of items')
                print(e)
        else:
            params = {
                'app_id': app_id,
                'currency': currency,
                'tradable': 1 if tradable else 0
            }

            url = API_URL + 'items/'

            r = self.make_request(put_auth_header=False, method='get', url=url, params=params)
            save_json(r, f'api/skinport/cache/items_{app_id}.json')
            return r
    
    def search(self, app_id: int, query: str, skip: int, sort: str = None, order: str = None, lock: int = None):
        """
        Search for items on skinport \n
        Cookies are needed for this

        Params:
            `app_id (int)`: app id
            `query (str)`: search query \n
            `skip (int)`: like page  \n
            `sort (str)`: by which parameter to sort (e.g. discount)  \n
            `order (str)`: asc or desc  \n
            `lock (int)`: days of trade lock  \n

        """
        url = MARKET_API_URL + f'browse/{app_id}'
    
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
        }

        r = self.make_request(put_auth_header=False, method='get', url=url, 
                              params=params, headers=headers,)
        return r

    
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

    def get_sale_history(self, app_id: int, currency: str, use_cached: bool):
        """
        Get sale statistics for all items

        Params:
            `app_id (int)`: app id of the app (730 = csgo, 570 = dota2, 252490 = rust, 440 = tf2)
            `currency (str)`: in which currency to show prices (see the list here: https://docs.skinport.com/#items)
            `use_cached (bool)`: return cached version
        """
        if use_cached:
            try:
                last_modif_date = get_last_modification_date(f'src/api/skinport/cache/sale_stats_{app_id}.json')
                print(f'Last modification of items: {last_modif_date}')
                sale_stats = open_json(f'api/skinport/cache/sale_stats_{app_id}.json')
                # sale_stats = Skinport.format_info(sale_stats)
                return sale_stats
            except Exception as e:
                print('There is no such cached version of items')
                print(e)
        else:
            url = API_URL + 'sales/history/'

            params = {
                'app_id': app_id,
                'currency': currency,
            }

            r = self.make_request(put_auth_header=False, method='get', url=url, params=params)
            save_json(r, f'api/skinport/cache/sale_stats_{app_id}.json')
            return r
    
    def get_items_out_of_stock(self, app_id: int, currency: str, use_cached: bool):
        """
        Get items that are out of stock 

        Params:
            `app_id (int)`: app id of the app (730 = csgo, 570 = dota2, 252490 = rust, 440 = tf2)
            `currency (str)`: in which currency to show prices (see the list here: https://docs.skinport.com/#items)
            `use_cached (bool)`: return cached version
        """
        if use_cached:
            try:
                last_modif_date = get_last_modification_date(f'src/api/skinport/cache/items_out_of_stock_{app_id}.json')
                print(f'Last modification of items: {last_modif_date}')
                items = open_json(f'api/skinport/cache/items_out_of_stock_{app_id}.json')
                # items = Skinport.format_info(items)
                return items
            except Exception as e:
                print('There is no such cached version of items')
                print(e)
        else:
            url = API_URL + 'sales/out-of-stock/'

            params = {
                'app_id': app_id,
                'currency': currency,
            }

            r = self.make_request(put_auth_header=False, method='get', url=url, params=params)
            save_json(r, f'api/skinport/items_out_of_stock_{app_id}.json')
            return r
