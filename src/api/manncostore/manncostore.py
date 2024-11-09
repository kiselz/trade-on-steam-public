from ..steam.enums.enums import AppIds
from ...browser.undetected_browser import UndetectedWedDriver 
from selenium import webdriver
from bs4 import BeautifulSoup
from typing import Literal
from datetime import datetime, timedelta
from ...config import get_config
from .enums import StatRequestType
from datetime import datetime
import re
import pytz
import time
import re
import cloudscraper


class Manncostore:
    MARKET_URL = 'https://mannco.store/'
    TF2_MARKET_URL = f'{MARKET_URL}tf2/'
    BASE_ITEM_URL = f'{MARKET_URL}item/' 
    SALE_FEE = 0.05

    def __init__(self):
        config = get_config()
        cookie = config['manncostore']['cookie']

        self.scraper = cloudscraper.create_scraper()
        self.scraper.headers['Cookie'] = cookie

        self.steam_id = self.get_logged_user_steam_id()

    def get_logged_user_steam_id(self):
        """
        Get steam id for the current logged in user
        """
        url = f'{Manncostore.MARKET_URL}profile'
        html = self.make_request(url=url, method='get', get_json=False)
        
        soup = BeautifulSoup(html, 'html.parser')
        export_btn = soup.select('button[type="submit"]')[1]
        export_btn_onclick = export_btn.get('onclick')
        if export_btn_onclick is None or type(export_btn_onclick) is list:
            raise Exception(f'cant get steam id for the logged in user! export btn onclick: {export_btn_onclick}')

        steam_id_regex = r'steamid=(\d+)'
        results = re.search(steam_id_regex, export_btn_onclick)
        steam_id = results.group(1)
        return steam_id

    @staticmethod
    def get_price_with_fee(price: float):
        return price * (1 - Manncostore.SALE_FEE)

    @staticmethod
    def get_url_hash_name(hash_name: str) -> str:
        """
        Get hash name used in item's url
        """
        hash_name = hash_name.replace('é', 'e')
        hash_name = hash_name.replace('ò', 'o')
        hash_name = hash_name.replace('ü', 'u')
        hash_name = hash_name.replace('ä', 'a')

        characters_to_delete = [
            '.', '(', ')', "'", ':', ',', '#', '!'
        ]
        for character in characters_to_delete:
            hash_name = hash_name.replace(character, '')
        url_hash_name = '-'.join(list(
            map(lambda name: name.lower(), 
                hash_name.split(' '))
        ))
        return url_hash_name 

    @staticmethod
    def get_market_url(app_id: int, hash_name: str) -> str | None:
        """
        Get market url for the given hash name
        """
        base_url = None
        if app_id == 440:
            base_url = Manncostore.BASE_ITEM_URL
        else:
            return None

        url_hash_name = Manncostore.get_url_hash_name(hash_name)
        market_url = f'{base_url}{app_id}-{url_hash_name}'
        return market_url 

    def make_request(self, get_json=True, **kwargs):
        debug_enabled = {
            "proxies": {
                "http": "http://127.0.0.1:8080/",
                "https": "https://127.0.0.1:8080/",
            },
            "verify": "/Users/aleksandr/.mitmproxy/mitmproxy-ca-cert.pem",
        }

        # kwargs.update(debug_enabled)

        r = self.scraper.request(**kwargs)
        if r.status_code == 302 or r.status_code == 404:
            print(f'Bad url: {kwargs["url"]}')
            return None
        if get_json:
            return r.json()
        else:
            return r.text

    def get_balance(self) -> int:
        url = Manncostore.MARKET_URL

        html = self.make_request(url=url, method='get', get_json=False)
        soup = BeautifulSoup(html, 'html.parser')
        span_balance = soup.select_one('span.account-balance')
        balance = int(float(span_balance.text.split(' ')[1]) * 100)
        return balance

    def get_items(self, app_id: int, query: str, skip: int, 
                  page: int,
                  price_order: Literal['DESC', 'ASC']=None,
                  deals_order: Literal['DESC', 'ASC']=None,
                  ):
        """
        Search for items for the given game

        Params:
            `app_id (int)` app id of the game
            `query (str)`: query
            `skip (int)`: how much items to skip
        """
        url = 'https://mannco.store/items/'

        params = {
                'game': app_id,
                'search': query,
                'page': page,
                'i': 0,
                'price': price_order,
                'deals': deals_order,
                'skip': skip,
        }

        items = self.make_request(url=url, method='get', params=params)
        return items

    def buy_items(self, item_ids: list[int|str]):
        url = f'{Manncostore.MARKET_URL}requests/cart.php?'

        params = {
                'type': 'balance'
        }
        data = {
                'last': ','.join(item_ids) + ',',
                'mail': '',
        }
        
        r = self.make_request(url=url, method='post', get_json=False, params=params, data=data)
        return r

    def get_price_table(self, app_id: AppIds) -> dict[str, int]:
        """
        Get current minimal prices for all items on manncostore
        """

        buy_prices = {}
        page = 1
        items = self.get_items(app_id.value, '', 100 * page, page, deals_order='DESC')
        while len(items) != 0:
            for item in items:
                name: str = item['name']
                price: int = item['price']
                if not buy_prices.get(name):
                    buy_prices[name] = price
                else:
                    buy_prices[name] = min(buy_prices[name], price)


            page += 1
            items = self.get_items(app_id.value, '', 100 * page, page, deals_order='DESC')
                
        return buy_prices

    def get_stats(self, type_: StatRequestType, page: int, search: str = '', searchbo: str = ''):
        url = f'{Manncostore.MARKET_URL}requests/stats.php'
        body = {
            'type': type_.value,
            'page': page,
            'steamid': self.steam_id,
            'search': search,
            'searchbo': searchbo,
        }
        r = self.make_request(url=url, method='post', data=body)
        return r 

    def get_site_inventory(self) -> dict[str, list]:
        url = f'{Manncostore.MARKET_URL}inventory/'
        html = self.make_request(url=url, method='get', get_json=False)

        soup = BeautifulSoup(html, 'html.parser')
        list_items = soup.select('li[data-h-game]')

        inventory = {}
        for list_item in list_items:
            hash_name = list_item.get('data-name')
            ids = list_item.get('data-id').split(',')

            inventory[hash_name] = ids

        return inventory


    def get_transaction_history(self, page: int, search: str = '', searchbo: str = ''):
        history = self.get_stats(StatRequestType.TRANSACTION_HISTORY, page, search, searchbo)
        return history

    def get_buy_prices(self, start_date: datetime, end_date: datetime) -> dict[str, float]:
        """
        Get buy prices for all items that were bought in a period between `start_date` and `end_date` \n
        For several identical items avg price is returned

        `start_date (int)`: start date of the period (should be less than end date), datetime object
        `end_date (int)`: end date of the period, datetime object
        """
        if start_date > end_date:
            raise Exception('start_date parameter should be less than end_date!')

        buy_prices = {}
        page = 1
        to_break = False
        while True:
            history = self.get_transaction_history(page)
            for entry in history:
                hash_name = entry['1']
                price = int(entry['2'])

                # if price is greater than 0, it's a buy operation
                # we need only sell operations 
                if price > 0:
                    continue

                # from now on it's sell operation for sure
                # get postive value from price
                price = -price

                date = datetime.fromtimestamp(int(entry['date']))
                if date > end_date:
                    continue
                elif date <= end_date and date >= start_date:
                    if not buy_prices.get(hash_name):
                        buy_prices[hash_name] = [price]
                    else:
                        buy_prices[hash_name].append(price)
                else:
                    to_break = True
                    break

            page += 1
            if to_break:
                break
        
        # at this moment, buy price table saves a list of all buy prices for a conrete hash name
        # calculate an avg buy price for every hash name
        buy_prices = {
                hash_name: sum(buy_prices[hash_name]) / len(buy_prices[hash_name]) for hash_name in buy_prices
        }

        return buy_prices

    @staticmethod
    def get_item_id(html: str) -> int:
        """
        Get mannco's item id from html page of the item
        """
        soup = BeautifulSoup(html, 'html.parser')
        image_meta_tag = soup.find('meta', attrs={'property': 'og:image'})
        image_url = image_meta_tag['content']

        item_id = image_url[image_url.rfind('/')+1:image_url.rfind('?')]
        try:
            return int(item_id)
        except Exception as e:
            return None

    def get_item_listings(self, app_id: int, hash_name: str, max_number: int = 25):
        """
        Get item's listings

        Params:
            `app_id (int)`: app id
            `hash_name (str)`: hash name
            `max_number (int)`: max number of listings to get
        """

        url = Manncostore.get_market_url(app_id, hash_name)
        html = self.make_request(get_json=False, method='get', url=url)
        if html is None:
            return []
        item_id = Manncostore.get_item_id(html)
        if item_id is None:
            print(f'Bad item id: {hash_name}')
            return []

        pagination_url = 'https://mannco.store/requests/itemPage.php?mode=getItemList'
        listings = []
        last_price = 0
        listings_count = 0
        for page in range(1, 10000000):
            body = {
                'page': page,
                'nbPerPage': 25,
                'id': item_id,
            }
            listings_html = self.make_request(get_json=False, method='post', url=pagination_url, data=body) 

            soup = BeautifulSoup(listings_html, 'html.parser')
            item_paginations = soup.find_all('tr', attrs={'class': 'itemListPagination'})
            if len(item_paginations) == 0:
                break
        
            for item_pagination in item_paginations:
                price_text = item_pagination.find('td', attrs={'class': 'ecurrency'}).text.strip()[1:]
                price = float(price_text.replace(',', ''))
                price = int(price * 100)

                steam_url = item_pagination.find_all('a', attrs={'class': 'btn-secondary'})[2]['href']

                item_id = item_pagination.select_one('a.acCart').get('itemid')

                if price == last_price:
                    listings[-1]['is_tradable_amount'] += 1
                    listings[-1]['steam_item_urls'].append(steam_url)
                else:
                    listings.append({
                        'price': price,
                        'id': item_id,
                        'is_tradable_amount': 1,
                        'steam_item_urls': [steam_url]
                    })
                    last_price = price

                listings_count += 1

                if max_number and listings_count >= max_number:
                    break
            if listings_count >= max_number:
                break

        return listings

    def get_item_sales(self, app_id: int, hash_name: str):
        """
        Get item's sale 
        """

        try_count = 0
        item_page_html = None
        while try_count < 2:
            url = Manncostore.get_market_url(app_id, hash_name)
            item_page_html = self.make_request(get_json=False, method='get', url=url)
            if item_page_html is None:
                print(f'No item\'s html {hash_name}')
                hash_name = 'Uncraftable ' + hash_name
                try_count += 1
            else:
                break

        if item_page_html is None:
            return None

        soup = BeautifulSoup(item_page_html, 'html.parser')
        scripts = soup.find_all('script')
        chart_js_script = None
        for script in scripts:
            if 'Jdate' in script.text:
                chart_js_script = script
                break
        
        if chart_js_script is None:
            print(f'No sale graph was found at {url}. You need to be logged in to see a graph')
            return []

        dates_pattern = r"let Jdate = \[(('[^']+',)+) \]"
        avg_prices_pattern = r"((parseFloat\(.+/.+\)\.toFixed\(2\)))+"

        dates = []
        dates_re_search = re.search(dates_pattern, chart_js_script.text)
        if dates_re_search is None:
            print(f'No sale data was found at {url}')
            return []
        dates_str = dates_re_search.group(1).replace("'", '').split(',')[:-1]
        for date_str in dates_str:
            date = datetime.strptime(date_str, '%Y-%m-%d')
            date = date.replace(tzinfo=pytz.utc) 
            timestamp = int(date.timestamp())
            dates.append(timestamp)
        # print(f'dates = {dates}')

        numbers_sold = []
        avg_prices = [] 
        avg_prices_str = re.search(avg_prices_pattern, chart_js_script.text).group(1).split(',')
        for avg_price_str in avg_prices_str:
            equation_str = avg_price_str[avg_price_str.index('(')+1:avg_price_str.index(')')] 
            total_price, number_sold = equation_str.split('/')
            total_price = int(float(total_price) * 100)
            number_sold = int(number_sold)

            avg_prices.append(total_price / number_sold)
            numbers_sold.append(number_sold)
        # # print(f'avg prices = {avg_prices}')
        # print(f'numbers sold = {numbers_sold}')

        sales = []
        for index, _ in enumerate(dates):
            number_sold = numbers_sold[index] 
            avg_price = avg_prices[index]
            date = dates[index]

            sales.append({
                'price': avg_price,
                'time': date,
                'count': number_sold
            })
        # print(f'sales = {sales}')
        return sales
    
    def get_sales_per_day(self, history_data: list):
        numbers_sold = sum(map(lambda entry: entry['count'], history_data))
        return numbers_sold / len(history_data)

    def get_avg_price(self, history_data: list) -> float:
        numbers_sold = sum(map(lambda entry: entry['count'], history_data))
        total_price = sum(map(lambda entry: entry['price'] * entry['count'], history_data))
        return total_price / numbers_sold if numbers_sold != 0 else 0

    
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

        # in the history data there are only timestamps of days without any hours, minutes, seconds
        curr_date = datetime.now(tz=pytz.utc)
        curr_date = curr_date.replace(hour=0, minute=0, second=0, microsecond=0)
        current_ts = curr_date.timestamp()
        
        delta = None
        if filter_type == 'week':
            delta = timedelta(days=7)
        elif filter_type == 'month':
            delta = timedelta(days=30)
        elif filter_type == 'year':
            delta = timedelta(days=365)
        elif filter_type == 'timestamp':
            current_ts = start_ts
            delta = start_ts - end_ts
        
        # print(f'current ts = {current_ts}, minimum ts = {current_ts - delta}')

        filtered_history_data = list(filter(
            lambda history: (history['time'] >= current_ts - int(delta.total_seconds())) and (history['time'] <= current_ts),
            history_data
        ))
        return filtered_history_data
