from ...browser.browser import Browser
from ...config import get_config
from typing import Literal
from urllib.parse import quote
import os
import json
import time
import requests


ITEM_SELECTOR = 'div.item'
ITEM_NAME_SELECTOR = '.value > span'
MORE_BUTTON_SELECTOR = '.btn-more'
ITEM_LINKS_SELECTOR = 'a.flex-row'
ITEM_DISCOUNT_SELECTOR = 'div.discount'
ITEM_PRICE_SELECTOR = 'div.amount'
ITEM_TIMER_SELECTOR = '.item-timer > span'

BASE_MARKET_URL = 'https://bitskins.com/market/'
BASE_API_URL = 'https://api.bitskins.com/'

class Bitskins():

    
    def __init__(self, browser: Browser = None):
        self.browser = browser
        self.api_key = get_config()['bitskins']['api_key']

    def make_request(self, *options, **kwargs):
        """
        General function for making requests. It just adds api key to headers and headers itself if it's not set
        """

        if not kwargs.get('headers'):
            kwargs['headers'] = {
                'User-Agent': 'Mozilla/5.0 (X11; CrOS x86_64 8172.45.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/51.0.2704.64 Safari/537.36'
            }

        additional_headers = {
            "x-apikey": self.api_key,
        }
        kwargs['headers'].update(additional_headers)
        
        debug_enabled = {
            "proxies": {
                "http": "http://127.0.0.1:8080/",
                "https": "https://127.0.0.1:8080/",
            },
            "verify": False,
        }
        # kwargs.update(debug_enabled)

        while True:
            r = requests.request(*options, **kwargs)
            if r.status_code == 429:
                # too many requests
                time.sleep(5)
            elif r.status_code == 200:
                return r.json()
    
    def get_items_with_most_discount_request(self, market: int, only_tradable: bool = True,
                                     discount_max: int = 70, discount_min: int = 0):
        """
        Search for items with most discount relative to steam based on the info from bitskins \n
        Uses the `Browser` class.

        Params:
            `market (int)`: appid of the game \n
            `only_tradable (bool)`: search for only tradable items \n
            `discount_max (int)`: max discount of items
            `discount_min (int)`: min discount of items
        """
        market_name = None
        if market == 730:
            market_name = 'csgo'
        elif market == 570:
            market_name = 'dota2'
        
        url = f'{BASE_API_URL}market/search/{market}'
        items_info = []
        item_names = set()
        
        for offset in range(0, 1501, 500):
            body = {
                "limit": 500,
                "offset": offset,
                "order": [
                    {
                        "field": "discount",
                        "order": "DESC"
                    }
                ],
                "where": {
                    "discount_from": discount_min,
                    "discount_to": discount_max,
                    "tradehold_to": 0 if only_tradable else 8
                }
            }

            response = self.make_request(method='POST', url=url, json=body)
            if len(response['list']) == 0:
                break

            for item in response['list']:
                item_name = item['name']
                if item_name in item_names:
                    continue
                
                item_link = f'{BASE_MARKET_URL}{market_name}/' + f"?search={{'order':[{{'field':'price','order'':'ASC'}}],'where':{{'skin_name':'{quote(item_name)}'}}}}"
                item_discount = item['discount']
                item_listings = self.get_item_listings_request(market, item_name)

                items_info.append({
                    'item_name': item_name,
                    'item_link': item_link,
                    'item_discount': item_discount,
                    'item_listings': item_listings,
                })
                item_names.add(item_name)
        save_json(items_info, 'items_info.json')
    
    def get_item_listings_request(self, market: int, item_name: str):
        """
        Get item listings

        Params:
            `market (int)`: appid of the game
            `item_name (str)`: name of the item
        """
        url = f'{BASE_API_URL}market/search/{market}'
        item_listings = []
        for offset in range(0, 1501, 500):
            body = {
                "limit": 500,
                "offset": offset,
                "order": [
                    {
                        "field": "price",
                        "order": "ASC"
                    }
                ],
                "where": {
                    "skin_name": item_name[:64],
                }
            }

            response = self.make_request(method='post', url=url, json=body)
            if len(response['list']) == 0:
                break
            
            last_price = 0
            for item in response['list']:
                price = item['price'] / 10
                tradehold = item['tradehold']

                if price != last_price:
                    item_listings.append(
                        {
                            "price": price,
                            "amount": 1,
                            "is_tradable_amount": 1 if tradehold == 0 else 0
                        }
                    )
                    last_price = price
                else:
                    item_listings[-1]['amount'] += 1
                    item_listings[-1]['is_tradable_amount'] += 1 if tradehold == 0 else 0
        return item_listings

    
    def get_items_with_most_discount_browser(self, market: Literal['csgo', 'dota2'], only_tradable: bool = True):
        """
        Search for items with most discount relative to steam based on the info from bitskins \n
        Uses the `Browser` class.

        Params:
            `market (str)`: name of the game \n
            `only_tradable (bool)`: search for only tradable items \n
        """

        if not self.browser:
            print('Browser is needed for that method')
            return

        URL = f'{BASE_MARKET_URL}{market}/' + '?search={{"offset":{offset},"order":[{{"field":"discount","order":"DESC"}}]'
        if only_tradable:
            URL += ',"where":{{"tradehold_to":0}}'
        URL += '}}'
        
        last_data = None
        try:
            last_data = open_json('items_info.json')
        except Exception:
            print(f'No data in items_info.json')

        if last_data:
            save_data = {
                'last_offset': last_data['last_offset'],
                'items_info': last_data['items_info'],
            }
        else:
            save_data = {
                'last_offset': 1000,
                'items_info': []
            }
        items_info = save_data['items_info']
        
        item_names = set()
        for item in items_info:
            item_names.add(item['item_name'])
        page = self.browser.context.new_page()

        for offset in range(last_data['last_offset'], 10000, 30):
            save_data['last_offset'] = offset
            
            page.goto(URL.format(offset=offset), timeout=0)

            page.locator(ITEM_SELECTOR).first.wait_for(timeout=0)
            items = page.locator(ITEM_SELECTOR).all()
            for item in items:
                item_name = item.locator(ITEM_NAME_SELECTOR).text_content()
                if item_name in item_names:
                    continue
                else:
                    item_names.add(item_name)
                
                item.hover()
                item.locator(MORE_BUTTON_SELECTOR).click()
                item_link = item.locator(ITEM_LINKS_SELECTOR).all()[1].get_attribute('href')
                item_link = 'https://bitskins.com' + item_link

                item_discount_percentage = item.locator(ITEM_DISCOUNT_SELECTOR).text_content()
                item_discount_percentage = item_discount_percentage.split()[-1]

                time.sleep(2)
                item_listings = self.get_item_listings_in_asc_order_browser(item_link, 20)
                time.sleep(2)

                items_info.append({
                    'item_name': item_name,
                    'item_link': item_link,
                    'item_discount': item_discount_percentage,
                    'item_listings': item_listings,
                })
            save_json(save_data, 'items_info.json')
            time.sleep(2)
    
    def get_item_listings_in_asc_order_browser(self, url: str, min_discount_percentage: int):
        """
        Get item listings in ascending order by price \n
        Current problems: \n
            1) price may be a little bit lower or higher (+-1) because of converting string to float \n
        
        Uses `Browser` class

        Params:
            `url (str)`: item listing url \n
            `min_discount_percentage (int)`: what is a minimum of a discount percentage
        """
        if not self.browser:
            print('Browser is needed for that method')
            return

        page = self.browser.context.new_page()
        URL = url + '?search={{"offset":{offset},"order":[{{"field":"price","order":"ASC"}}]}}'
        item_listings = []
        last_price = 0
        for offset in range(0, 10000, 30):

            url = URL.format(offset=offset)
            page.goto(url)

            page.locator(ITEM_SELECTOR).first.wait_for()
            if 'offset' not in page.url and offset != 0:
                break

            items = page.locator(ITEM_SELECTOR).all()
            for item in items:
                item_price = item.locator(ITEM_PRICE_SELECTOR).text_content()[1:].replace(',', '')
                item_price = int(float(item_price) * 100)
                is_tradable = 'Tradable' in item.locator(ITEM_TIMER_SELECTOR).text_content()

                item_discount_percentage = 0
                if item.locator(ITEM_DISCOUNT_SELECTOR).is_visible(timeout=100):
                    item_discount_percentage = item.locator(ITEM_DISCOUNT_SELECTOR).text_content()
                    item_discount_percentage = item_discount_percentage.split()[-1][:-1]
                    item_discount_percentage = int(item_discount_percentage)

                if item_discount_percentage < min_discount_percentage:
                    continue

                if last_price != item_price:
                    last_price = item_price
                    item_listings.append({
                        'price': item_price,
                        'amount': 1,
                        'is_tradable_amount': 1 if is_tradable else 0
                    })
                else:
                    item_listings[-1]['amount'] += 1
                    item_listings[-1]['is_tradable_amount'] += 1 if is_tradable else 0
            
            time.sleep(2)
        
        page.close()
        return item_listings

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


