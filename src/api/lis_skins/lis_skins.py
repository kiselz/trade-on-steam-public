from typing import Literal
from ...utils import save_json
from ..steam.enums.enums import AppIds
from ...config import get_config
from ...browser.browser import Browser
import requests
from bs4 import BeautifulSoup
from playwright_stealth import stealth_sync
from playwright.sync_api._generated import Page
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium import webdriver
import cloudscraper
import math
import time


BASE_URL = 'https://lis-skins.ru/'
MARKET_URL = f'{BASE_URL}market/'

SupportedAppIds = Literal[
        AppIds.CSGO,
        AppIds.DOTA2,
        AppIds.RUST
]

class Lis_Skins:
    def __init__(self) -> None:
        config = get_config()
        self.user_agent = config['lis_skins']['user_agent']
        self.cookies = config['lis_skins']['cookies']
        self.scraper = cloudscraper.create_scraper()

    def make_request(self, get_json=True, **kwargs):
        """
        General method for making requests.

        Params:
            The same as in the `requests.request` method
        """

        debug_enabled = {
            'proxies': {
                "http": "http://127.0.0.1:8080/",
                "https": "https://127.0.0.1:8080/",
            },
            'verify': False,
        }
        # kwargs.update(debug_enabled)

        # if not kwargs.get('headers'):
        #     kwargs['headers'] = {}
        #
        # kwargs['headers'].update({
        #     'user-agent': self.user_agent,
        #     'cookies': self.cookies
        # })

        while True:
            r = self.scraper.request(**kwargs)
            if r.status_code == 429:
                print(f'response status = 429, waiting 10 sec')
                time.sleep(10)
            elif r.status_code == 200:
                break
            else:
                r.raise_for_status()
        if get_json:
            return r.json()
        else:
            return r.text

    @classmethod
    def get_market_url(cls, hash_name: str, app_id: AppIds):
        hash_name = hash_name.replace('(', '').replace(')', '').replace('|', '')
        hash_name = hash_name.replace(' ', '-').lower()
        url = f'{BASE_URL}market/{app_id.name.lower()}/{hash_name}'
        return url
    
    def get_market_export(self, app_id: SupportedAppIds, type_: Literal['full', 'unlocked', 'locked'],
                          days_lock_count: int | None = None, format_response: bool = True):
        if type_ == 'locked'and days_lock_count is None:
            raise Exception('Expected parameter `days_lock_count`, because you try to retireve locked skins')

        url = f'{BASE_URL}market_export_json/api_{app_id.name.lower()}'
        if type_ == 'full' or type_ == 'unlocked':
            url += f'_{type_}.json'
        elif type_ == 'locked':
            url += f'_lock_{days_lock_count}_days.json'
        else:
            raise Exception(f'Wrong value for `type` ({type_}), expected `full`, `unlocked`, `locked`')

        filename = url[url.rindex('/')+1:]

        export = self.make_request(method='get', url=url)
        if export['status'] != 'success':
            raise Exception(f'did not manage to get market export, response: {export}')

        # convert from list of items to dict of items
        if not format_response:
            save_json(export, f'api/lis_skins/info/{filename}')
            return export
        
        items = {}    
        for item in export['items']:
            hash_name = item['name']
            price = item['price']
            id_ = item['id']
            
            if hash_name in items:
                items[hash_name]['item_listings'].append({
                    'price': price,
                    'id': id_,
                })
            else:
                items[hash_name] = {
                    'hash_name': hash_name,
                    'item_listings': [{
                        'price': price,
                        'id': id_,
                    }]
                }

        for _, entry in items.items():
            entry['item_listings'].sort(key=lambda listing: listing['price'])
        save_json(items, f'api/lis_skins/info/formatted_{filename}')
        return items


    def get_items_with_most_discount(self, game: str, page: int, without_hold: bool = True):
        """
        Get items with their listings on the given page

        Params:
            `game (str)`: game
            `page (int)`: page number
        """

        url = MARKET_URL + f'{game}/'

        params = {
            'sort_by': 'hot',
            'ajax': 1,
            'page': page,
        }

        r = self.make_request(method='get', url=url, params=params)

        soup = BeautifulSoup(r['skins'], 'html.parser')

        skin_cards = soup.find_all('div', attrs={'class': 'market_item'})

        items = []
        for card in skin_cards:
            link_name = card.find('a', attrs={'class': 'name'})
            names_parts = []
            for name_part in link_name.findChildren('div', recursive=False):
                names_parts.append(name_part.text)
            
            hash_name = " ".join(names_parts)
            market_url = card.get('data-link')
            listings = self.get_item_listings(market_url, without_hold)

            items.append({
                'market_hash_name': hash_name,
                'lis_skins_url': market_url,
                'item_listings': listings,
            })
            print(f'added the item: {items}')
            time.sleep(1)
        return items

    def get_item_listings(self, item_market_url: str, without_hold: bool = False):
        """
        Get item listings
        
        Params:
            `item_market_url (str)`: item market url
        """

        params = {
            'page': 1,
            'ajax': 1,
            'sort_by': 'price_asc',
        }

        if without_hold:
            params['hold'] = -1

        r = self.make_request(method='get', url=item_market_url, params=params)
        total_pages = math.ceil(int(r['total_text'].split()[0]) / 50)

        if total_pages == 0:
            return []

        listings = []
        for page in range(1, total_pages+1):
            params['page'] = page
            r = self.make_request(method='get', url=item_market_url, params=params)

            soup = BeautifulSoup(r['skins'], 'html.parser')

            items_div = soup.select('div.item.row')
            for item_div in items_div:
                # get hold days
                hold_date_div = item_div.select_one('div.unhold-date')
                if 'unholded' in hold_date_div.get('class'):
                    hold_days = 0
                else:
                    hold_days = int(hold_date_div.select_one('span').text.split()[0])

                price_div = item_div.select_one('div.price')
                price = int(float(price_div.text.split()[0]) * 100)
                listings.append({
                    'price': price,
                    'amount': 1,
                    'hold_days': hold_days,
                })

            # time.sleep(1)

        return listings

    def get_balance(self) -> float:
        return 0
            
    def buy_item(self, item_id: int):
        pass
