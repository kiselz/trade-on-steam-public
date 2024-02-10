from ...browser.browser import Browser
from urllib.parse import quote
from playwright.sync_api import TimeoutError
import time
import os
import json
import requests


# selectors in item card
ITEM_CARD_SELECTOR = '.ItemCardNew_wrapper__phLcV'
TRADELOCK_DELAY_SELECTOR = '.DelayedDeliveryCard_delay__s8F4n'
ITEM_PAGE_SELECTOR = '.ItemCardNew_container__CX1a_ > a'
ITEM_PRICE_SELECTOR = '.ItemCardNewBody_pricePrimary__pqq_k'
ITEM_FILLER_SELECTOR = '.ItemCardNew_filler____xIr'
CARD_ITEM_NAME_SELECTOR = '.ItemCardNewBody_name__SYDXg'
STAT_TRAK_SPAN_SELECTOR = '.ItemCardNewBody_statTrak__Vify2'

# selectors on item's page
PAGE_ITEM_NAME_SELECTOR = '.ItemTitle_header__7a9e7 > h1'
ITEM_WEAR_SELECTOR = '.ItemDetails_wear__2Bwfz'

NEXT_PAGE_SELECTOR = '.Pager_next__HLqQ7'

API_URL = 'https://api.gamerpay.gg/'
MARKET_URL = 'https://gamerpay.gg/'


class GamerPayMarket:
    def __init__(self, browser: Browser):
        self.browser = browser
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
        }    

    def make_request(self, *args, **kwargs):
        """
        General function for making requests. It just sets headers
        """

        additional_pararms = {
            "headers": self.headers,
        }
        debug_enabled = {
            "proxies": {
                "http": "http://127.0.0.1:8080/",
                "https": "https://127.0.0.1:8080/",
            },
            "verify": False,
        }
        # kwargs.update(debug_enabled)

        if kwargs.get('headers'):
            kwargs['headers'].update(additional_pararms['headers'])
        else:
            kwargs.update(additional_pararms)

        request_try_count = 0
        while True:
            try:
                if request_try_count >= 6:
                    return None

                request_try_count += 1
                r = requests.request(*args, **kwargs)
                return r.json()
            except Exception as e:
                print(f'gamerpay request error: {e}')
                time.sleep(3)

    def search_by_discount(self, query: str, page: int, trade_locked: int):
        """
        Search by the most discount

        Params:
            `query (str)`: query
            `page (int)`: page numbre
        """
        url = API_URL + 'feed/'

        params = {
            'page': page,
            'query': query,
            'sortBy': 'deals',
            'tradeLocked': trade_locked,
            'ascending': 'true',
            'market': 'steam',
        }

        r = self.make_request(method='get', url=url, params=params)
        return r
    
    def search_by_lowest_price(self, query: str, page: int, trade_locked: int):
        """
        Search by the lowest price 

        Params:
            `query (str)`: query
            `page (int)`: page numbre
        """
        url = API_URL + 'feed/'

        params = {
            'page': page,
            'query': query,
            'sortBy': 'price',
            'tradeLockedDays': trade_locked,
            'ascending': 'true',
            'market': 'steam',
        }

        r = self.make_request(method='get', url=url, params=params)
        return r

    def get_item_listings(self, app_id: int, hash_name: str, max_page_count: int = 2):
        if app_id != 730:
            print('gamerpay only supports csgo')
            return []
        
        listings = []
        page_count = 1
        while True:
            results = self.search_by_lowest_price(hash_name, page_count, 0)
            last_price = -1
            for entry in results['items']:
                # check if some wrong items are returned in the search response
                if entry['name'] not in hash_name:
                    continue

                if entry['price'] != last_price:
                    last_price = entry['price']
                    listings.append({
                        'price': entry['price'],
                        'is_tradable_amount': 1,
                    })
                else:
                    listings[-1]['is_tradable_amount'] += 1
                
            if not results['hasMore']:
                break

            page_count += 1
            if page_count >= max_page_count:
                break
        return listings

    @staticmethod
    def get_market_url(app_id: int, hash_name: str):
        """
        Get market url for the given item
        """
        if app_id != 730:
            print("can't generate a gamerpay market link for not csgo item")
            return ''
        return MARKET_URL + f'?query={quote(hash_name)}&page=1&sortBy=price&ascending=true'

    def get_items_with_most_discount_browser(self, start_page: int):
        """
        Get items with most discount relative to steam prices

        Params:
            start_page (int): number of page from which start to explore items
        """

        if not self.browser:
            print('Browser is needed for that method')
            return
        
        page = self.browser.context.new_page()
        items_info = []
        item_names = []
        for page_number in range(start_page, 401):
            URL = f'https://gamerpay.gg/buy?sortBy=deals&ascending=true&page={page_number}'
            page.goto(URL, wait_until='domcontentloaded')

            while True:
                is_not_loaded = True
                try:
                    page.locator(ITEM_PRICE_SELECTOR).first.wait_for()
                    is_not_loaded = False
                except TimeoutError:
                    print('Page is not loading, waiting 30 secs')
                    time.sleep(30)
                    page.reload()
                
                if not is_not_loaded:
                    break

            prices = page.locator(ITEM_PRICE_SELECTOR)
            item_cards = page.locator(ITEM_CARD_SELECTOR, has=prices).all()
            for item_card in item_cards:
                item_page_url = 'https://gamerpay.gg' + item_card.locator(ITEM_PAGE_SELECTOR).get_attribute('href')
                item_page = self.browser.context.new_page()
                
                item_page.goto(item_page_url, wait_until='domcontentloaded')
                while True:
                    is_not_loaded = True 
                    try:
                        item_page.locator(PAGE_ITEM_NAME_SELECTOR).is_visible()
                        is_not_loaded = False
                    except TimeoutError:
                        print('Page is not loading, waiting 30 secs')
                        time.sleep(30)
                        item_page.reload()
                    
                    if not is_not_loaded:
                        break

                item_name = item_page.locator(PAGE_ITEM_NAME_SELECTOR).first.evaluate('el => el.childNodes[0].textContent')
                
                if item_page.locator(ITEM_WEAR_SELECTOR).is_visible():
                    item_wear = item_page.locator(ITEM_WEAR_SELECTOR).text_content()
                    item_wear = ' '.join(item_wear.split()[:-1])
                else:
                    item_wear = ''

                market_hash_name = item_name + (f' ({item_wear})' if item_wear != '' else '')
                print(market_hash_name)

                if market_hash_name in item_names:
                    item_page.close()
                    continue

                item_url = f'https://gamerpay.gg/buy?query={quote(item_name)}&page=1&wear={quote(item_wear)}&sortBy=price&ascending=true'
                item_listings = self.get_item_listings_in_asc_order_browser(item_name, item_url)

                items_info.append({
                    'market_hash_name': market_hash_name,
                    'gamerpay_link': item_url,
                    'item_listings': item_listings,
                })
                item_names.append(market_hash_name)
                save_json(items_info, 'items_info.json')
                item_page.close()
        
        return items_info

    def get_item_listings_in_asc_order_browser(self, item_name: str, url: str):
        """
        Get all item listings on market in ascending order by price

        Params:
            item_name (str): name of the item \n
            url (str): item listings url
        
        Returns:
            item_listings (list): list of item's listings
        """

        page = self.browser.context.new_page()
        page.goto(url, wait_until='domcontentloaded')

        item_listings = []
        last_price = 0
        while True:
            try:
                page.locator(ITEM_PRICE_SELECTOR).first.wait_for()
            except TimeoutError:
                print('Page is not loading, waiting 30 secs')
                time.sleep(30)
                page.reload()
                continue

            prices = page.locator(ITEM_PRICE_SELECTOR)
            item_cards = page.locator(ITEM_CARD_SELECTOR, has=prices).all()
            for item_card in item_cards:
                price = float(item_card.locator(ITEM_PRICE_SELECTOR).text_content()[1:].replace(',', '')) * 100
                
                site_short_item_name = item_card.locator(CARD_ITEM_NAME_SELECTOR).text_content()
                item_name_split = item_name.split(' | ')
                if len(item_name_split) >= 2:
                    short_item_name = item_name_split[1]
                else:
                    short_item_name = item_name_split[0]
                
                if 'Souvenir' in item_name:
                    short_item_name += ' (Souvenir)'
                is_stat_trak = item_card.locator(STAT_TRAK_SPAN_SELECTOR).is_visible()

                # check if item card shows the needed item
                if site_short_item_name == short_item_name and not(('StatTrak™' in item_name) ^ is_stat_trak):
                    trade_delay = 0
                    if item_card.locator(TRADELOCK_DELAY_SELECTOR).is_visible():
                        trade_delay = item_card.locator(TRADELOCK_DELAY_SELECTOR).text_content()
                        trade_delay = trade_delay.split()[0]

                    if last_price != price:
                        item_listings.append({
                            'price': price,
                            'amount': 1,
                            'is_tradable_amount': 1 if trade_delay == 0 else 0
                        })
                    else:
                        item_listings[-1]['amount'] += 1
                        item_listings[-1]['is_tradable_amount'] += 1 if trade_delay == 0 else 0
                    
                    last_price = price
            
            if page.locator(NEXT_PAGE_SELECTOR).is_visible():
                page.locator(NEXT_PAGE_SELECTOR).click()
            else:
                break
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