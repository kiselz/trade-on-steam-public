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
import ssl
import os
import math
import time


MARKET_BASE_URL = 'https://lis-skins.ru/market/'

class Lis_Skins:
    def __init__(self) -> None:
        config = get_config()
        self.user_agent = config['lis_skins']['user_agent']
        self.cookies = config['lis_skins']['cookies']

        self.session = requests.session()
        self.session.headers.update({
            'user-agent': self.user_agent,
            'cookies': self.cookies,
        })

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
        kwargs.update(debug_enabled)

        while True:
            r = self.session.request(**kwargs)
            if r.status_code == 429:
                time.sleep(10)
            elif r.status_code == 200:
                break
            elif r.status_code == 403:
                self.refresh_cookies(None)
        if get_json:
            return r.json()
        else:
            return r.text
    
    def refresh_cookies(self, browser: Browser):
        """
        Refresh cookies to avoid getting 403 status code

        Params:
            `browser (Browser)`: browser instance
        """

        options = webdriver.ChromeOptions()
        options.add_argument(f'--user-data-dir=./some_data_dir_yes')

        driver = uc.Chrome(headless=False, use_subprocess=False,
                           options=options)
        
        # finding all pids of google chrome
        stream = os.popen('ps aux | grep "some_data_dir_yes" | grep -v grep')
        lines = stream.readlines()
        pids = [line.split()[1] for line in lines]

        print(f'pids = {pids}')

        driver.get('https://lis-skins.ru/')

        time.sleep(10)

        # choosing the right one pid
        good_pid = None
        for pid in pids:
            stream = os.popen(f'sendkeys -p {pid} -c "a"')
            output = stream.readlines()
            print(f'just output = {output}')
            if 'Application with process id' not in output:
                print(f'yes, output = {output}')
                good_pid = pid
                break

        if len(driver.find_elements(By.CSS_SELECTOR, 'div.block')) == 0:
            os.system(f'sendkeys -p {good_pid} -c "<c:t:command>"')
            time.sleep(2)
            os.system(f'sendkeys -p {good_pid} -c "<c:a:command><c:delete><p:1>https://lis-skins.ru<c:enter>"')
            time.sleep(5)

        cookies_set = driver.get_cookies()
        cookies_list = [f'{cookie["name"]}={cookie["value"]}' for cookie in cookies_set]
        cookies_str = "; ".join(cookies_list)
        self.session.headers['cookie'] = cookies_str
        
        user_agent = driver.execute_script("return navigator.userAgent")
        self.session.headers['user-agent'] = user_agent

        driver.switch_to.window(driver.window_handles[0])
        driver.close()

        os.system(f'kill -9 {good_pid}')

    def get_items_with_most_discount(self, game: str, page: int):
        """
        Get items with their listings on the given page

        Params:
            `game (str)`: game
            `page (int)`: page number
        """

        url = MARKET_BASE_URL + f'{game}/'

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
            listings = self.get_item_listings(market_url)

            items.append({
                'market_hash_name': hash_name,
                'lis_skins_url': market_url,
                'item_listings': listings,
            })
            time.sleep(1)
        return items

    def get_item_listings(self, item_market_url: str):
        """
        Get item listings
        
        Params:
            `item_market_url (str)`: item market url
        """

        params = {
            'page': 1,
            'ajax': 1,
            'hold': -1,
            'sort_by': 'price_asc',
        }
        r = self.make_request(method='get', url=item_market_url, params=params)
        total_pages = math.ceil(int(r['total_text'].split()[0]) / 50)

        if total_pages == 0:
            return []
        else:
            listings = []
            for page in range(1, total_pages+1):
                params['page'] = page
                r = self.make_request(method='get', url=item_market_url, params=params)
                soup = BeautifulSoup(r['skins'], 'html.parser')

                prices_div = soup.find_all('div', attrs={'class': 'price'})
                for price_div in prices_div:
                    price = int(float(price_div.text.split()[0]) * 100)
                    if len(listings) == 0 or listings[-1]['price'] != price:
                        listings.append({
                            'price': price,
                            'amount': 1
                        })
                    else:
                        listings[-1]['amount'] += 1
                
                time.sleep(1)

            return listings
            