from ...browser.undetected_browser import UndetectedWedDriver 
from selenium import webdriver
from urllib.parse import urlencode
from bs4 import BeautifulSoup
from typing import Literal
from datetime import datetime, timedelta
from pyvirtualdisplay import Display
import pytz
import time
import brotli
import os
import requests
import re


class Manncostore:
    MARKET_URL = 'https://mannco.store/'
    TF2_MARKET_URL = f'{MARKET_URL}tf2/'
    BASE_ITEM_URL = f'{MARKET_URL}item/' 
    SALE_FEE = 0.05

    def __init__(self):
        self.driver: UndetectedWedDriver = None

    def init_display(self):
        pass
        # self.display = Display(size=(1920, 1080))
        # self.display.start()


    def init_browser(self) -> UndetectedWedDriver:
        options = webdriver.ChromeOptions()
        options.add_argument(f'--user-data-dir=./manncostore_data_dir')
        options.add_argument('--headless=new')
        options.add_argument("--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.3")
        options.add_argument('--no-sandbox')
        driver = UndetectedWedDriver(headless=False, use_subprocess=False, 
                                     options=options, )

        # user_agent = driver.execute_script('return navigator.userAgent')
        # print(user_agent) # Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.3
        # time.sleep(999999)

        # driver.get(Manncostore.TF2_MARKET_URL)

        return driver

    def __enter__(self):
        self.init_display()
        self.driver = self.init_browser()
        return self

    def __exit__(self, *args: any):
        self.driver.close()
        if self.display:
            self.display.stop()

    @staticmethod
    def get_price_with_fee(price: int):
        return price * (1 - Manncostore.SALE_FEE)

    @staticmethod
    def get_url_hash_name(hash_name: str) -> str:
        """
        Get hash name used in item's url
        """
        characters_to_delete = [
            '.', '(', ')', "'", ':', ',', '#'
        ]
        for character in characters_to_delete:
            hash_name = hash_name.replace(character, '')
        url_hash_name = '-'.join(list(
            map(lambda name: name.lower(), 
                hash_name.split(' '))
        ))
        return url_hash_name 

    @staticmethod
    def get_market_url(app_id: int, hash_name: str) -> str:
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
            "verify": False,
        }

        # kwargs.update(debug_enabled)
        requests.packages.urllib3.disable_warnings(
            requests.packages.urllib3.exceptions.InsecureRequestWarning)

        r = self.driver.request(**kwargs)
        if r.status_code == 302 or r.status_code == 404:
            print(f'Bad url: {kwargs["url"]}')
            return None
        if get_json:
            return r.json()
        else:
            return r.text

    def get_items(self, app_id: int, query: str, skip: int, 
                  price_order: Literal['DESC', 'ASC']=None,
                  deals_order: Literal['DESC', 'ASC']=None,
                  ):
        """
        Search for items for the given game

        Params:
            `app_id (int)` app id of the game
            `query (str)`: query
            `skip (int)`: how much items to skip
            `
        """
        url = 'https://mannco.store/items'

        params = {
            'a': '', # ?
            'b': '', # ?
            'c': '', # ?
            'd': '', # ?
            'e': query, # query
            'f': '' if price_order is None else price_order, # price order 
            'g': '' if deals_order is None else deals_order, # deal order
            'h': 1, # ?
            'i': 0, # ?
            'game': app_id, # app id
            'j': 1, # ?
            'k': '', # ?
            'l': '', # ?
            'm': '', # ?
            'n': '', # ?
            'o': '', # ?
            'p': '', # ?
            'q': '-', # ?
            's': '', # ?
            't': '', # ?
            'skip': skip # how much items to skip
        }

        items = self.make_request(url=url, method='post', query=params)
        return items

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
            listings_html = self.make_request(get_json=False, method='post', 
                                          url=pagination_url, data=body) 

            soup = BeautifulSoup(listings_html, 'html.parser')
            item_paginations = soup.find_all('tr', attrs={'class': 'itemListPagination'})
            if len(item_paginations) == 0:
                break
        
            for item_pagination in item_paginations:
                price = float(item_pagination.find('td', attrs={'class': 'ecurrency'}).text.strip()[1:])
                price = int(price * 100)

                steam_url = item_pagination.find_all('a', attrs={'class': 'btn-secondary'})[2]['href']

                if price == last_price:
                    listings[-1]['is_tradable_amount'] += 1
                    listings[-1]['steam_item_urls'].append(steam_url)
                else:
                    listings.append({
                        'price': price,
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

        url = Manncostore.get_market_url(app_id, hash_name)
        item_page_html = self.make_request(get_json=False, method='get', url=url)
        if item_page_html is None:
            print(f'No item\'s html {hash_name}')
            return []

        soup = BeautifulSoup(item_page_html, 'html.parser')
        scripts = soup.find_all('script')
        chart_js_script = None
        for script in scripts:
            if 'Jdate' in script.text:
                chart_js_script = script
                break
        
        if chart_js_script is None:
            print(f'No sale graph was found at {url}')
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

    def get_avg_price(self, history_data: list):
        numbers_sold = sum(map(lambda entry: entry['count'], history_data))
        total_price = sum(map(lambda entry: entry['price'] * entry['count'], history_data))
        return total_price / numbers_sold

    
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