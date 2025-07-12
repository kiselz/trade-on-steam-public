from asyncio import current_task
import requests
import os
import re
import copy
import time
import cloudscraper
import ssl
from ...config import get_config
from ...browser.browser import Browser
from urllib.parse import urlencode
from playwright.sync_api._generated import Route
from playwright.sync_api._generated import Request
from playwright.sync_api._generated import Response
from asyncio.exceptions import CancelledError
from typing import Literal, Generator, Optional
from waiting import wait
from urllib.parse import quote
from requests.exceptions import ProxyError
from ...googledocs.googledocs import get_trading_items
from ..steam.steam_api import SteamApi
from ..steam.enums import AppIds, Currency
from datetime import datetime, timedelta
from ...utils import save_json, open_json
from .enums import Phase


CSGO_API_URL = 'https://market.csgo.com/api/'
CSGO_MARKET_URL = 'https://market.csgo.com/en/'
DOTA2_API_URL = 'https://market.dota2.net/api/'
DOTA2_MARKET_URL = 'https://market.dota2.net/'
RUST_API_URL = 'https://rust.tm/api/'
RUST_MARKET_URL = 'https://rust.tm/'
TF2_API_URL = 'https://tf2.tm/api/'
TF2_MARKET_URL = 'https://tf2.tm/'

VERIFICATION_DIV_SELECTOR = 'div.cf-browser-verification'
SITE_ICON_SELECTOR = 'mat-icon.mat-icon'
SEARCH_INPUT_SELECTOR = 'input[placeholder="Quick search"]'
SEARCH_BUTTON_SELECTOR = 'div.input-button.ng-star-inserted.is-background'


class TmMarketApi():
    SALE_FEE = 0.05

    def __init__(self, account: str = 'chatthong', browser: Browser = None, 
                 refresh_access_token: bool = False, create_cloud_scraper: bool = False):
        self.browser = browser
        self.account = account

        config = get_config()
        try:
            self.api_key = config['csgo-tm']['api_key'][account]
            self.pay_pass = config['csgo-tm']['pay_pass'][account]
        except KeyError:
            self.api_key, self.pay_pass = '', ''

        self.access_token = None
        if refresh_access_token:
            steam = SteamApi(account)
            self.access_token = steam.get_webapi_token()
            print(f'[{self.account}] access token: {self.access_token}')

        if create_cloud_scraper:
            # self.scraper = cloudscraper.create_scraper(ssl_context=ssl._create_unverified_context())
            self.scraper = cloudscraper.create_scraper()
    

    def make_request(self, get_json=True, put_api_key=True, use_cloud_scraper=False,
                     *options, **kwargs):
        """
        General function for requests. It just adds api-key to query
        """

        additional_params = {
            'key': self.api_key,
        }


        if put_api_key and not use_cloud_scraper:
            if kwargs.get('params', None):
                kwargs['params'].update(additional_params)
            else:
                kwargs['params'] = additional_params
        
        debug_enabled = {
            'proxies': {
                "http": "http://127.0.0.1:8080/",
                "https": "https://127.0.0.1:8080/",
            },
            'verify': False,
        }
        # kwargs.update(debug_enabled)

        # for httpx request lib
        proxies_enabled = {
            'proxies': 'http://127.0.0.1:9002/',
            # 'verify': False,
        }
        # kwargs.update(proxies_enabled)
        
        if not use_cloud_scraper:
            request_lib = requests
        else:
            if not self.scraper:
                raise Exception('Called function make_request with `use_cloud_scaper` but there doesnt exist one. You should create TmMarketApi with enabled `create_cloud_scraper` option')
            request_lib = self.scraper
            # kwargs['headers'] = {}
            # kwargs['headers']['user-agent'] = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.3'

        # request_lib = httpx

        while True:
            try:
                r = request_lib.request(*options, **kwargs)
                if r.status_code == 200:
                    break
                elif r.status_code == 404:
                    # no item was found on old market design
                    return None
                elif r.status_code >= 500 and r.status_code <= 599:
                    print(f'tm_market_api.make_request({kwargs}) response has 5xx status code, waiting 3 seconds and retrying again')
                    time.sleep(3)
                else:
                    r.raise_for_status()
            except ProxyError as e:
                print(f'tm market api make request exception: {e}')
                time.sleep(3)
        if get_json:
            return r.json()
        else:
            return r.text
        
    def get_api_url(self, game: str, ending: str = 'v2') -> str:
        """
        Get api url for given game

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
            `ending (str)`: end of the api url (https://market.csgo.com/api/{ending}) \n
        
        Returns:
            `api_url (str)`: api url for given game
        """
        if game == 'csgo':
            return CSGO_API_URL + ending
        elif game == 'dota2':
            return DOTA2_API_URL + ending
        elif game == 'rust':
            return RUST_API_URL + ending
        elif game == 'tf2':
            return TF2_API_URL + ending
    
    @staticmethod
    def get_price_with_fee(price: int):
        return price * (1 - TmMarketApi.SALE_FEE) 

    @staticmethod
    def get_market_url(app_id: Literal[730, 570, 252490, 440], item_name: str = None) -> str:
        """
        Get market url for given game

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
            `item_name (str)`: name of the item
        
        Returns:
            `market_url (str)`: market url for given game
        """
        game = SteamApi.get_game(app_id)
        base_url = ''
        if game == 'csgo':
            base_url = CSGO_MARKET_URL
        elif game == 'dota2':
            base_url = DOTA2_MARKET_URL
        elif game == 'rust':
            base_url = RUST_MARKET_URL
        elif game == 'tf2':
            base_url = TF2_MARKET_URL
        
        if item_name is None:
            return base_url
        else:
            url = base_url + '?' + urlencode({'search': item_name})
            return url

    def refresh_access_token(self) -> bool:
        """
        refresh access token for enabling sales
        """
        steam = SteamApi(self.account, force_refresh_cookies=True)
        self.access_token = steam.get_webapi_token()
        return self.access_token is not None

    def get_balance(self) -> int:
        """
        Get balance on the site
        """
        url = self.get_api_url('csgo') + '/get-money'
        r = self.make_request(url=url, method='get')
        return int(r['money'] * 100)

    def money_send(self, receiver_api_key: str, amount: int):
        """
        Send money from current tm market account to the given
        """
        url = f'{self.get_api_url(AppIds.CSGO.name.lower())}/money-send/{amount}/{self.api_key}'

        params = {
            'key': receiver_api_key,
            'pay_pass': self.pay_pass,
        }

        r = self.make_request(url=url, method='get', params=params)
        return r

    def get_operation_history(self, start_date: int, end_date: int, game: str):
        """
        Get operational history (withdrawal, buying, selling, deposit) \n
        See here https://market.csgo.com/en/api/content/sell_buy#operation-history for more info

        Params:
            `start_date (int)`: unix timestamp of start date \n
            `end_date (int)`: unix timestamp of end date \n
            `game (str)`: name of the platform (csgo, dota2, ...) \n
        
        Returns:
            js (dict): operational history
        """

        URL = f'{self.get_api_url(game)}/operation-history'
        
        params = {
            'date': start_date,
            'date_end': end_date,
        }

        js = self.make_request(method='get', url=URL, params=params)
        return js['data']
    
    def get_item_prices(self, game: str, currency: str, format_response: bool = False):
        """
        Get volume and prices of all items on the marketplace
        """
        currency = currency.upper() 
        url = f'{self.get_api_url(game)}/prices/{currency}.json'

        js = self.make_request(url=url, method='get', put_api_key=False)
        if format_response:
            price_table = {item['market_hash_name']: int(item['price'].replace('.', '')) for item in js['items']}
            return price_table
        else:
            return js
    
    def get_history(self, start_date: int, end_date: int, game: str):
        """
        Get history of only sells

        Params:
            `start_date (int)`: unix timestamp of start date \n
            `end_date (int)`: unix timestamp of end date \n
            `game (str)`: name of the platform (csgo, dota2, ...) \n
        """

        URL = f'{self.get_api_url(game)}/history'
        
        params = {
            'date': start_date,
            'date_end': end_date,
        }

        js = self.make_request(method='get', url=URL, params=params)
        return js
    
    def get_sale_stat(self, start_date: int, end_date: int, game: str, tracking_id: str = None):
        """
        Get only sale statistics for time between start_date and end_date
        Params:
            `start_date (int)`: unix timestamp of start date \n
            `end_date (int)`: unix timestamp of end date \n
            `game (str)`: name of the platform (csgo, dota2, ...) \n
            `tracking_id (str)`: tracking id of sell. Should be setted in google docs \n
        
        Returns:
            sale_stat (dict): sale statistics for the given period
        """

        history = self.get_history(start_date, end_date, game)['data']

        start_datetime = datetime.fromtimestamp(start_date)        
        end_datetime = datetime.fromtimestamp(end_date)        

        sale_stat = {
            'time_period': f'{start_datetime.date()} - {end_datetime.date()}',
            'total_cost': 0,
            'total_revenue': 0,
            'total_profit': 0,
            'roi': 0,
            'items': {},
        }
        items = get_trading_items(tracking_id)

        for operation in history:
            if not operation.get('market_hash_name'):
                continue
            
            market_hash_name = operation['market_hash_name']
            if operation['event'] == 'sell' and operation['stage'] == "2":
                sale_stat['total_revenue'] += int(operation['received'])

                if items.get(market_hash_name) is None:
                    print(f'No buy price for {market_hash_name}')
                    # buy_price = int(operation['received'])
                    continue

                buy_price = items[market_hash_name]['buy_price']
                
                if not sale_stat['items'].get(market_hash_name):
                    sale_stat['items'][market_hash_name] = {}
                    sale_stat['items'][market_hash_name]['buy_price'] = buy_price
                    sale_stat['items'][market_hash_name]['total_sell_revenue'] = int(operation['received'])
                    sale_stat['items'][market_hash_name]['total_amount'] = 1
                else:
                    sale_stat['items'][market_hash_name]['total_sell_revenue'] += int(operation['received'])
                    sale_stat['items'][market_hash_name]['total_amount'] += 1
        
        for key in sale_stat['items']:
            item = sale_stat['items'][key]
            item['total_sell_profit'] = item['total_sell_revenue'] - item['buy_price'] * item['total_amount']
            item['roi'] = (item['total_sell_profit'] / (item['buy_price'] * item['total_amount'])) * 100

            sale_stat['total_profit'] += item['total_sell_profit']
            sale_stat['total_cost'] += item['buy_price'] * item['total_amount']
        
        sale_stat['roi'] = (sale_stat['total_profit'] / sale_stat['total_cost']) * 100
        return sale_stat

    def get_buy_prices(self, app_id: AppIds, start_date: datetime, end_date: datetime) -> dict[str, float]:
        curr_date = start_date + timedelta(days=1)

        days_count = max(int((end_date - start_date).days), 1)
        print(f'days count: {days_count}')
        entries = []
        
        # create copy of start date to not change the passed datetime object
        start_date_copy = datetime(
            year=start_date.year,
            month=start_date.month,
            day=start_date.day,
            hour=start_date.hour,
            minute=start_date.minute,
            second=start_date.second,
            microsecond=start_date.microsecond
        )

        for _ in range(days_count):
            operations_history = self.get_operation_history(int(start_date_copy.timestamp()), int(curr_date.timestamp()), app_id.name.lower())
            entries.extend(operations_history)
            curr_date += timedelta(days=1)
            start_date_copy += timedelta(days=1)

        buy_prices = {}
        for operation in entries:
            if operation['event'] != 'buy':
                continue

            hash_name = operation['market_hash_name']
            buy_price = int(operation['paid'])

            if buy_prices.get(hash_name):
                buy_prices[hash_name].append(buy_price)
                pass
            else:
                buy_prices[hash_name] = [buy_price]

        for hash_name, prices in buy_prices.items():
            s = sum(prices)
            count = len(prices)
            avg_price = s / count
            buy_prices[hash_name] = avg_price
        
        # print(f'is "" in buy prices?: {"StatTrak™ Glock-18 | Winterized (Field-Tested)" in buy_prices}')

        return buy_prices


    def get_price_list(self, game: str, currency: str):
        """
        Get price list for all items

        Params:
            `game (str)`: name of the platform (csgo, dota2, ...) \n
            `currency (str)`: currency to display prices (rub, usd, eur)
        """

        URL = f'{self.get_api_url(game)}/prices/{currency.upper()}.json'

        r = requests.get(url=URL).text
        dir = os.path.dirname(os.path.abspath(__file__))
        with open(f'{dir}/{currency.upper()}.json', 'w') as file:
            file.write(r)

    def get_all_offers(self, app_id: AppIds, currency: Currency) -> tuple[dict, dict[str, list]]:
        """
        Get all offers on tm market

        Params:
            `app_id (AppIds)`: app id \n
            `currency (str)`: currency to display prices (rub, usd, eur)
        """
        url = f'{self.get_api_url(app_id.name.lower(), "")}/full-export/{currency.name.upper()}.json'

        js = self.make_request(url=url, method='get', put_api_key=False)

        # map each index to the corresponding key and vice versa
        keys_mapping = {}
        for index, key in enumerate(js['format']):
            keys_mapping[index] = key
            keys_mapping[key] = index

        # for memory efficiency delete certain keys
        keys_to_delete = [
            'classid', 'instanceid', 'real_instance', 'old_price', 'type', 'chance_to_transfer',
            'base_id',
        ]

        items_offers = {}
        for item in js['items']:
            url = f'{self.get_api_url(app_id.name.lower(), "")}full-export/{item}'

            offers = self.make_request(url=url, method='get', put_api_key=False)
            for offer in offers:
                offer_dict = {}
                for index, value in enumerate(offer):
                    key = keys_mapping[index]
                    offer_dict[key] = value

                hash_name = offer_dict['market_hash_name']

                if not items_offers.get(hash_name):
                    items_offers[hash_name] = []
                
                offer = [offer[index] for index in range(len(offer)) if keys_mapping[index] not in keys_to_delete]
                items_offers[hash_name].append(offer)

        for hash_name, offers in items_offers.items():
            # sort offers by price
            offers.sort(key=lambda offer: offer[0])

        # shift keys indicies because of deleted keys
        keys_to_delete.sort(key=lambda key: keys_mapping[key])
        for deleted_keys_count, key in enumerate(keys_to_delete):
            key_index = keys_mapping[key]
            for index in range(key_index+1, len(js['format'])-deleted_keys_count):
                key_to_shift = keys_mapping[index]
                keys_mapping[key_to_shift] -= 1
                keys_mapping[index-1] = key_to_shift
                del keys_mapping[index]
            del keys_mapping[key]

        return keys_mapping, items_offers

    def get_item_sale_info_browser(self, game: str, market_hash_name: str):
        """
        Get buy and sell orders with sales history by market hash name \n
        Attention: method requires browser

        Params:
            `game (str)`: name of the game \n
            `market_hash_name (str): name of the item \n
        
        Returns:

        """

        if self.browser:
            context = self.browser.context
            page = context.new_page()

            URL = TmMarketApi.get_market_url(game, market_hash_name)
            bid_ask_data = []
            history_data = []
            """Func for intercepting responses"""
            def response_interceptor(response: Response):
                try:
                    js = response.json()
                    if js['data'].get('bidAsk', None):
                        bid_ask_data.append(js)
                    elif js['data'].get('history', None):
                        history_data.append(js)
                except Exception:
                    pass
                except CancelledError:
                    # happens when parsing json (js = response.json())
                    print(f'item name: {market_hash_name}')
                    print(f'page url: {page.url}')
                    pass
            
            while True:
                to_break = False
                try:
                    page.goto(URL, timeout=60000)
                    to_break = True
                except Exception:
                    pass

                if to_break:
                    break

            
            try:
                page.locator(VERIFICATION_DIV_SELECTOR).wait_for(timeout=5000)
            except Exception:
                pass


            page.locator(f'a[title="{market_hash_name}"]').first.wait_for()
            page.locator(f'a[title="{market_hash_name}"]').first.click()

            page.on('response', response_interceptor)

            # wait for title
            page.locator('h1.name.clickable').first.wait_for()

            # loading
            page.locator('div.progress').first.wait_for()
            page.locator('app-chart-loading').first.wait_for(state='hidden', timeout=60000)
            # loading is done
            page.locator('div.bar-info').first.wait_for()

            js_scroll_func = '\
            async() => { \
                const delay = ms => new Promise(resolve => setTimeout(resolve, ms)); \
                for (let i = 0; i <= document.body.scrollHeight; i += 100) { \
                    window.scrollTo(0, i); \
                    await delay(100); \
                }\
            }'

            # scroll to bottom
            page.evaluate(js_scroll_func)
            
            # i need to fix it somehow
            if len(bid_ask_data) == 0:
                prices = page.locator('div.center').all_text_contents()

                sell_orders_total = len(page.locator('div.right > span').all())
                lowest_sell_order_amount = page.locator('div.right > span').last.text_content()
                lowest_sell_order_price = prices[sell_orders_total-1][1:]


                lowest_buy_order_price = prices[sell_orders_total][1:]
                lowest_buy_order_amount = page.locator('div.left > span').first.text_content()

                bid_ask_data.append({
                    'data': {
                        'bidAsk': {
                            'ask': [
                                {
                                    'price': float(lowest_sell_order_price),
                                    'total': int(lowest_sell_order_amount)
                                }
                            ],
                            'bid': [
                                {
                                    'price': float(lowest_buy_order_price),
                                    'total': int(lowest_buy_order_amount),
                                }
                            ],
                        }
                    }
                })

        page.locator('g.highcharts-markers > path').first.wait_for(timeout=5000)

        # wait(lambda: len(history_data) > 0, timeout_seconds=20)
        while len(history_data) == 0:
            time.sleep(10)
            page.reload(timeout=60000)
            page.locator('g.highcharts-markers > path').first.wait_for(timeout=0)
            page.evaluate(js_scroll_func)

        sale_data = {
            'bidAsk': bid_ask_data[0],
            'history': history_data[0]
        }
        
        page.close()
        return sale_data
    
    def get_sales_per_day(self, history_data: list, days_count: int = 0):
        """
        Get average amount of sales per day last week \n

        Params:
            `history_data (list)`: history data (list of objects with at least "time" key)
            `days_cout (int)`: how many days the history contains 

        """
        last_date = datetime.fromtimestamp(history_data[0]['time'])
        first_date = datetime.fromtimestamp(history_data[-1]['time'])
        days_diff = last_date - first_date
        days = max(days_diff.days, 1)
        return len(history_data) / days

    @classmethod
    def get_sales_per_day(cls, history_data: list, days_count: int = 0):
        """
        Get average amount of sales per day last week \n

        Params:
            `history_data (list)`: history data (list of objects with at least "time" key)
            `days_cout (int)`: how many days the history contains 

        """
        last_date = datetime.fromtimestamp(history_data[0]['time'])
        first_date = datetime.fromtimestamp(history_data[-1]['time'])
        days_diff = last_date - first_date
        days = max(days_diff.days, 1)
        return len(history_data) / days
    
    def get_avg_price(self, history_data: list) -> int:
        """
        Get average price of the given sales

        Params:
            `history_data (list)`: history data (list of objects with at least "price" and "count" keys)
        """
        total_price = total_count = 0
        for entry in history_data:
            total_price += entry['price'] * 100 * entry['count']
            total_count += entry['count']
        if total_count == 0:
            return 0
        return int(total_price / total_count)

    def filter_history(self, history_data: list, filter_type: Literal['week', 'month', 'year', 'timestamp'],
                       start_ts: int = None, end_ts: int = None):
        """
        Filter history data to show only data for last week, month or year \n

        Params:
            `history_data (list)`: history data (list of objects with at least "time" key) \n
            `filter_type (str)`: filter for last week, month or year \n
            `start_ts (int)`: start timestamp for filtering (only if filter_type is 'timestamp') UPPER BOUND \n
            `end_ts (int)`: end timestamp for filtering (only if filter_type is 'timestamp') BOTTOM BOUND \n
        """

        current_ts = int(time.time())
        
        # seconds in a day
        delta = 24 * 60 * 60
        if filter_type == 'week':
            delta *= 7
        elif filter_type == 'month':
            delta *= 30
        elif filter_type == 'year':
            delta *= 365
        elif filter_type == 'timestamp':
            current_ts = start_ts
            delta = start_ts - end_ts
        
        filtered_history_data = list(filter(
            lambda history: (history['time'] >= current_ts - delta) and (history['time'] <= current_ts),
            history_data
        ))
        return filtered_history_data
    
    def search_items_most_profit(self, game: str, min_price: float, max_price: float, page_number: int):
        """
        Search for items that has most profit (according to the site)

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
            `min_price (float)`: min price of items in rubles \n
            `max_price (float)`: max price of items in rubles \n
            `page_number (float)`: page number (from zero) \n
        """
        url = self.get_api_url(game, 'graphql')

        query = """
        query items($count: Int, $filters: [FilterInputType], $page: Int, $order: OrderInputType!) {
            items(count: $count, filters: $filters, page: $page, order: $order) {
                paginatorInfo {
                    count
                    currentPage
                    hasMorePages
                    lastPage
                    perPage
                    total
                    __typename
                }
                filters {
                    id
                    items {
                        color
                        enabled
                        id
                        name
                        value
                        image
                        __typename
                    }
                    max
                    min
                    name
                    order
                    type
                    value
                    __typename
                }
                meta {
                    title
                    description
                    __typename
                }
                data {
                    color
                    id
                    currency
                    stattrak
                    slot
                    popularity
                    features
                    rarity
                    rarity_ext {
                        id
                        name
                        __typename
                    }
                    ctp
                    quality
                    phase
                    descriptions {
                        type
                        value
                        __typename
                    }
                    type
                    tags {
                        category
                        category_name
                        localized_category_name
                        localized_tag_name
                        internal_name
                        name
                        value {
                        name
                        link
                        __typename
                        }
                        __typename
                    }
                    image_512
                    image_100
                    image_150
                    image_300
                    seo {
                        category
                        type
                        __typename
                    }
                    market_hash_name
                    market_name
                    price
                    stickers {
                        image
                        name
                        __typename
                    }
                    __typename
                }
                paginatorInfo {
                    count
                    currentPage
                    hasMorePages
                    lastPage
                    perPage
                    total
                    __typename
                }
                __typename
            }
        }
        """
        js = {
            "query": query,
            "variables": {
                "filters": [
                    {
                    "id": "price",
                    "min": f"{min_price}",
                    "max": f"{max_price}"
                    }
                ],
                "order": {
                    "id": "profit",
                    "direction": "desc"
                },
                "page": page_number,
                "count": 400
            }
        }
        headers = {
            'Referer': CSGO_MARKET_URL,
            'app-settings': 'lang=en; currency=RUB'
        }
        r = self.make_request(method='post', url=url, headers=headers, json=js)
        return r


    def get_outbidded_items_on_sale(self, game: str):
        """
        Get items on sale that are not 1st in sell orders

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
        """

        items_on_sale = self.get_items_on_sale(game)['items']
        outbidded_items = []
        for item in items_on_sale:
            market_hash_name = item['market_hash_name']
            if item['status'] == "1" and market_hash_name not in outbidded_items:
                sell_orders = self.get_item_sell_orders(market_hash_name)
                
                lowest_price = sell_orders[0]['price']
                my_price = int(item['price'] * 100)

                if my_price > lowest_price:
                    print(f'{market_hash_name}: My price = {my_price}, current price = {lowest_price}')
                    outbidded_items.append(market_hash_name)
        return outbidded_items


    def get_items_on_sale(self, game: str):
        """
        Get items that were put up on sale

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
        """

        url = self.get_api_url(game) + '/items'

        r = self.make_request(method='get', url=url)
        return r
    
    def get_sellable_items(self, game: str):
        """
        Get items that were not put up for sale \n

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
        """

        url = self.get_api_url(game) + '/my-inventory'

        r = self.make_request(method='get', url=url)
        return r
    
    def update_inventory(self, game: str):
        url = self.get_api_url(game) + '/update-inventory'

        r = self.make_request(method='get', url=url)
        print(f'TmMarketApi ({self.account}) update-inventory response: {r}')
        return r

    def buy_item(self, app_id: AppIds, hash_name: str, price: int, order_id: int = None,
                 custom_id: str = None):
        """
        Buy item. 
        In order to buy an item, one should automatically accept an incoming trade offer.
        In this project it's done through class in `trade_offer_manager.py` in the 
        `tm_market_auto_selling.py` script.
        
        Params:
            `app_id (AppIds)`: name of the platform (csgo, dota2, tf2, rust) \n
            `hash_name (str)`: market hash name \n
            `price (int)`: price in kopeiki, and 1/10 cents in case of usd or eur \n
            `order_id (int)`: item id to buy. The price argument should match to the price in the order \n
            `custom_id (str)`: id to track buy information. Max number of characters is 50. \n
        
        If item_id is not set, the most cheapest item will be bought (but with the price not greater than given)
        Otherwise the price should be equal to the price in the order with this item_id
        """
        url = self.get_api_url(app_id.name.lower()) + '/buy'
        
        params = {
            'hash_name': hash_name,
            'price': price,
        }
        
        if order_id is not None:
            params['id'] = order_id
        if custom_id is not None:
            params['custom_id'] = custom_id

        r = self.make_request(method='get', url=url, params=params)
        return r
    
    def buy_item_for(self, app_id: AppIds, hash_name: str, price: int, 
                     order_id: int | None = None,
                     custom_id: str | None = None,
                     partner: str | None = None,
                     token: str | None = None):
        """
        Buy item for (https://market.csgo.com/en/api/content/sell_buy#buy) \n
        
        Params:
            `app_id (AppIds)`: name of the platform (csgo, dota2, tf2, rust) \n
            `hash_name (str)`: market hash name \n
            `price (int)`: price in kopeiki, and 1/10 cents in case of usd or eur \n
            `item_id (int)`: item id to buy \n
            `custom_id (str)`: id to track buy information. Max number of characters is 50. \n
            `partner (str)`: parameter 'partner' of the trade link of the account the trade shuold be sent to \n
            `token (str)`: parameter 'token' of the trade link of the account the trade shuold be sent to \n
        
        If item_id is not set, the most cheapest item will be bought (but with the price not greater than given)
        Otherwise the price should be equal to the price in the order with this item_id
        """
        if (partner is None and token is not None) or (partner is not None and token is None):
            raise Exception('buy item for method: "partner" and "token" parameters shuold be set together!')

        url = self.get_api_url(app_id.name.lower()) + '/buy'
        
        params = {
            'hash_name': hash_name,
            'price': price,
        }
        
        if order_id is not None:
            params['id'] = order_id
        if custom_id is not None:
            params['custom_id'] = custom_id
        if partner is not None:
            params['partner'] = partner
            params['token'] = token

        r = self.make_request(method='get', url=url, params=params)
        return r

    def get_buy_info_by_custom_id(self, game: str, custom_id: str):
        """
        Get buy info by custom id

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
            `custom_id (str)`: id that was given in `self.buy_item` method
        """
        url = self.get_api_url(game) + '/get-buy-info-by-custom-id'

        params = {
            'custom_id': custom_id
        }

        r = self.make_request(method='get', url=url, params=params)
        return r
    
    def sell_item(self, game: str, item_id: str, price: int, currency: str):
        """
        Sell item

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
            item_id (str): steam item id (possible to get through `self.get_sellable_items`) \n
            price (int): price in kopeiki, and 1/10 cents in case of usd or eur \n
            currency (str): RUB, USD, EUR
        """
        url = self.get_api_url(game) + '/add-to-sale'

        params = {
            'price': price,
            'id': item_id,
            'cur': currency,
        }

        r = self.make_request(method='get', url=url, params=params)
        return r
    
    def ping(self, game: str):
        url = self.get_api_url(game) + '/ping'

        r = self.make_request(method='get', url=url)
        return r

    def ping_new(self, game: str):
        url = self.get_api_url(game) + '/ping-new'

        js = {
            'access_token': self.access_token
        }
        r = self.make_request(method='post', url=url, json=js)
        print(f'[{self.account}] ping new response: {r}')
        return r


    def set_price(self, game: str, item_id: str, price: int, currency: str):
        """
        Change price of an item that is already on sale

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
            item_id (str): steam item id (possible to get through `self.get_sellable_items`) \n
            price (int): price in kopeiki, and 1/10 cents in case of usd or eur \n
            currency (str): RUB, USD, EUR
        """
        url = self.get_api_url(game) + '/set-price'

        params = {
            'price': price,
            'item_id': item_id,
            'cur': currency,
        }

        r = self.make_request(method='get', url=url, params=params)
        return r
    
    def get_item_sales(self, app_id: int, hash_name: str) -> list:
        game = SteamApi.get_game(app_id)
        
        if game == 'rust' or game == 'tf2':
            return self.get_item_sale_history_old(game, hash_name)
        elif game == 'dota2' or game == 'csgo':
            return self.get_item_last_50_sales(game, hash_name)[1]
        # too much requests make site unaccessible for some time
        # so for now i will get only last 50 sales for csgo
        elif game == 'csgo':
            return self.get_item_latest_sales(game, hash_name)
        else:
            raise Exception(f'unsupported game: {game}')

    def get_item_sale_history_old(self, game: str, hash_name: str):
        """
        Get sale history for an item on old version of market \n
        The prices in return result are in RUBLES \n
        The times are in ascending order (from lowest int to highest)

        Params:
            `game (str)`: name of the game (dota2, tf2, rust) \n
            `hash_name (str)`: market hash name
        """
        sell_orders = self.get_item_sell_orders(game, hash_name, False)
        print(f'sell orders = {sell_orders}')
        if type(sell_orders['data']) is list and len(sell_orders['data']) == 0:
            return []
        else:
            # the length should be not zero and the type is dict
            first_sell_order = sell_orders['data'][hash_name][0]
            
            class_id = first_sell_order['class']
            instance_id = first_sell_order['instance']

            market_url = self.get_market_url(game) + f'item/{class_id}-{instance_id}-{quote(hash_name)}'
            r = self.make_request(method='get', url=market_url, get_json=False, put_api_key=False)
            if r is None:
                # item was not found
                return []

            history_data_pattern = r"(\[[^\[\]]+\, [^\]\[]+\],)+"
            m = re.search(history_data_pattern, r)
            
            sale_history_str = m.group(0)
            sale_history = []
            for entry in sale_history_str.split('],'):
                if entry == '' or ',' not in entry or 'div' in entry:
                    print(f'No history data for {hash_name}')
                    continue
                try:
                    ts, price = entry.split(',')
                    ts = ts[1:]
                except Exception as e:
                    print(f"ERROR: {hash_name}")
                    return []

                # time given in milliseconds, i need just seconds
                ts = int(ts) / 1000
                price = float(price)
                sale_history.append({
                    'price': price,
                    'time': ts,
                    'count': 1,
                })
            return sale_history

    def get_item_last_50_sales(self, game: str, hash_name: str):
        """
        Get item's last 50 sales and avg price

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
            `hash_name (str)`: item name
        """
        url = self.get_api_url(game) + '/get-list-items-info'

        params = {
            'list_hash_name[]': hash_name
        }
        
        r = self.make_request(method='get', url=url, params=params)
        history = []
        if type(r['data']) is list and len(r['data']) == 0:
            return 0, history
        
        for entry in r['data'][hash_name]['history']:
            history.append({
                'price': entry[1],
                'time': entry[0],
                'count': 1,
            })
        return r['data'][hash_name]['average'], history

    def get_item_latest_sales(self, game: str, market_hash_name: str) -> list:
        """
        Get item's sell history (graphql request)

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
            `market_hash_name (str)`: item name
        """
        if getattr(self, 'scraper') is None:
            Exception('To request a graphql api of tm market, create tm market api instance with enabled `create_cloud_scraper` flag')

        url = self.get_api_url(game, 'graphql')

        query = """
        query history($market_hash_name: String!, $phase: String) {
            history(market_hash_name: $market_hash_name, phase: $phase) {
                price
                time
                count
                currency
                __typename
            }
        }
        """
        json = {
            'query': query,
            'variables': {
                'market_hash_name': market_hash_name,
                'phase': "",
            }
        }

        headers = {
            'app-settings': 'lang=ru; currency=USD',
            'Referer': CSGO_MARKET_URL
        }

        r = self.make_request(use_cloud_scraper=True, put_api_key=False, 
                              method='post', url=url, headers=headers, 
                              json=json)
        return r['data']['history']

    @staticmethod
    def buy_from_sell_orders(sell_orders: list, buy_amount: int) -> list:
        """
        'Buy' from the given sell_orders and get the result \n
        Sell orders are from `self.get_item_sell_orders` method
        """
        lindex = 0

        new_sell_orders = copy.deepcopy(sell_orders)

        while buy_amount > 0:
            if lindex == len(new_sell_orders):
                break
            
            if new_sell_orders[lindex]['extra']['volume'] <= buy_amount:
                buy_amount -= new_sell_orders[lindex]['extra']['volume']
                lindex += 1
            else:
                new_sell_orders[lindex]['extra']['volume'] -= buy_amount
                buy_amount = 0
        
        return new_sell_orders[lindex:]



    def get_item_listings(self, app_id: int, hash_name: str, format_output: bool = True):
        game = SteamApi.get_game(app_id)
        return self.get_item_sell_orders(game, hash_name, format_output)

    def get_item_bid_ask(self, game: str, market_hash_name: str):
        """
        Get item's sell and buy orders

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
            `market_hash_name (str)`: item name
        """
        
        url = self.get_api_url(game, 'graphql')

        query = """
        query bidAsk($market_hash_name: String!, $phase: String) {
            bidAsk(market_hash_name: $market_hash_name, phase: $phase) {
                bid {
                    price
                    state
                    date
                    total
                    __typename
                }
                ask {
                    price
                    total
                    __typename
                }
                currency
                __typename
            }
        }
        """
        json = {
            'query': query,
            'variables': {
                'market_hash_name': market_hash_name,
            }
        }
        headers = {
            'app-settings': 'lang=ru; currency=RUB',
            'Referer': CSGO_MARKET_URL
        }

        r = self.make_request(method='post', url=url, headers=headers, json=json)
        return r['data']['bidAsk']

    def view_item(self, game: str, hash_name: str):
        """
        Get item's statistics (discount, popularity, current price)

        Pararms:
            `game (str)`: name of the game (should be equal to 'csgo') \n
            `hash_name (str)`: market hash name
        """
        if game != 'csgo':
            print('view item method works only for csgo')
            return 

        url = self.get_api_url(game, 'graphql')
        query = """
        query viewItem($id: String, $market_hash_name: String!, $phase: String) {
            viewItem(id: $id, market_hash_name: $market_hash_name, phase: $phase) {
                asset
                color
                price
                itemtype
                quality
                popularity
                ctp
                seo {
                    category
                    type
                    __typename
                }
                meta {
                    title
                    description
                    __typename
                }
                jsonSchema
                rarity
                rarity_ext {
                    id
                    name
                    __typename
                }
                slot
                stattrak
                stattrak_name
                quality
                links {
                    view_3d
                    view_in_game
                    view_screenshot
                    view_refresh_image
                    __typename
                }
                stickers {
                    image
                    name
                    id
                    price
                    currency
                    __typename
                }
                tags {
                    category
                    category_name
                    internal_name
                    localized_category_name
                    localized_tag_name
                    name
                    value {
                        link
                        name
                        __typename
                    }
                    __typename
                }
                type
                currency
                descriptions {
                    type
                    value
                    rarity
                    __typename
                }
                features
                float {
                    paintindex
                    paintseed
                    paintwear
                    screenshot
                    __typename
                }
                id
                my_item
                my_order {
                    price
                    total
                    __typename
                }
                my_notify {
                    price
                    __typename
                }
                status
                image_512
                market_hash_name
                market_name
                market_name_ext {
                    subtitle
                    title
                    __typename
                }
                quality_ext {
                    id
                    subtitle
                    title
                    __typename
                }
                phase
                phase_short
                seller {
                    nick
                    avatar
                    chance_to_transfer
                    steam_lvl
                    profile
                    hidden
                    __typename
                }
                __typename
            }
        }
        """

        json = {
            'query': query,
            'variables': {
                'market_hash_name': hash_name,
            } 
        }
        headers = {
            'app-settings': 'lang=ru; currency=RUB',
            'Referer': CSGO_MARKET_URL
        }
        r = self.make_request(url=url, method='post', headers=headers, json=json)
        return r
    
    def get_item_sell_orders(self, game: str, market_hash_name: str, format_output: bool = True):
        """
        Get item's first 500 sell orders (prices are in kopeiki) \n
        I'm using it only for getting item id for graphql requests

        Params:
            `game (str)`: name of the platform (csgo, dota2, tf2, rust) \n
            `market_hash_name (str)`: item name \n
            `format_output (bool)`: output list of objects with only "price" and "amount" keys
        """
        url = self.get_api_url(game) + '/search-list-items-by-hash-name-all'

        query = {
            'list_hash_name[]': market_hash_name,
            'extended': 1,
        }

        r = self.make_request(method='get', url=url, params=query)

        if format_output:
            sell_orders = []
            last_price = 0
            if len(r['data']) == 0:
                return [{
                    'price': 0,
                    'is_tradable_amount': 0
                }]
            for order in r['data'][market_hash_name]:
                if last_price != int(order['price']):
                    sell_orders.append({
                        'price': int(order['price']),
                        'is_tradable_amount': 1
                    })
                    last_price = int(order['price'])
                else:
                    sell_orders[-1]['is_tradable_amount'] += 1
            
            return sell_orders
        else:
            return r
    
    def trade_request_give_p2p_all(self, game: str):
        url = self.get_api_url(game) + '/trade-request-give-p2p-all'

        r = self.make_request(method='get', url=url)
        return r

    def trades(self, game: str, extended: int = 1):
        url = self.get_api_url(game) + '/trades'

        params = {
            'extended': extended,
        }
        r = self.make_request(method='get', url=url, params=params)
        return r
    
    def trade_ready(self, game: str, trade_offer_id: int):
        url = self.get_api_url(game) + '/trade-ready'

        params = {
            'tradeoffer': trade_offer_id,
        }
        r = self.make_request(method='get', url=url, params=params)
        print(f'TmMarketApi: Trade offer {trade_offer_id} ready, response: {r}')
        return r

    def get_ws_token(self) -> str:
        url = self.get_api_url('csgo') + '/get-ws-token'
        r = self.make_request(url=url, method='get')
        if r['success']:
            return r['token']
        else:
            raise Exception(f'did not manage to get ws token, response: {r}')

    def get_all_highest_buy_orders(self, game: str, currency: Currency):
        """
        docs: https://market.csgo.com/en/api/content/start#orders
        response format: 
            {
                "success": true, 
                "items": [{"market_hash_name": "...", "price": 739.56}, ...]
            }
        """
        url = self.get_api_url(game) + f'/prices/orders/{currency.name.upper()}.json'
        r = self.make_request(url=url, method='get', put_api_key=False)
        return r
    
    def get_my_buy_orders(self, game: str, page: int = 0):
        """
        docs: https://market.csgo.com/en/api/content/orders#get-orders
        """
        url = self.get_api_url(game) + '/get-orders'
        query = {
            'page': page,
        }
        r = self.make_request(url=url, method='get', params=query)
        return r

    def set_buy_order(
            self, 
            game: str,
            hash_name: str, 
            count: int, 
            price: int, 
            phase: Optional[Phase],
            partner_id : Optional[str],
            token_id: Optional[str],
        ):
        """
        docs: https://market.csgo.com/en/api/content/orders#set-order
        """
        url = self.get_api_url(game) + '/set-order'
        query = {
            'market_hash_name': hash_name,
            'count': count,
            'price': price,
        }
        if phase is not None:
            query['phase'] = phase.name
        if partner_id is not None:
            query['partner'] = partner_id
        if token_id is not None:
            query['token'] = token_id
        r = self.make_request(url=url, method='get', params=query)
        return r

    def get_buy_orders_log(
            self,
            game: str,
            page: int = 0,
        ):
        """
        docs: https://market.csgo.com/en/api/content/orders#get-orders
        """
        url = self.get_api_url(game) + '/get-orders-log'
        query = {
            'page': page,
        }

        r = self.make_request(url=url, method='get', params=query)
        return r

    def delete_buy_orders(
            self,
            game: str,
        ):
        """
        docs: https://market.csgo.com/en/api/content/orders#delete-orders
        """
        url = self.get_api_url(game) + '/delete-orders'
        r = self.make_request(url=url, method='get')
        return r
        
    def save_names_dict(self):
        url = self.get_api_url('csgo') + '/dictionary/names.json'

        r = self.make_request(url=url, method='get', put_api_key=False)
        if r['success']:
            items = r['items']
            save_json(items, 'api/tm_market/info/names.json')
        else:
            raise Exception(f'did not manage to save nameid dict, response: {r}')

    def open_names_dict(self) -> dict[str, str]:
        names = open_json('api/tm_market/info/names.json')

        names_dict = {}
        for name in names:
            id_, hash_name = name['id'], name['hash_name']
            names_dict[id_] = hash_name

        return names_dict

