import cloudscraper
from bs4 import BeautifulSoup
import re
from datetime import datetime
import pytz
import time
import math

def get_item_listings(item_market_url: str):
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
    r = scraper.request(method='get', url=item_market_url, params=params).json()
    total_pages = math.ceil(int(r['total_text'].split()[0]) / 50)

    if total_pages == 0:
        return []

    listings = []
    for page in range(1, total_pages+1):
        params['page'] = page
        r = scraper.request(method='get', url=item_market_url, params=params).json()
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

MARKET_BASE_URL = 'https://lis-skins.ru/market/'
scraper = cloudscraper.create_scraper()
game = 'cs2'
page = 1
url = MARKET_BASE_URL + f'{game}/'

params = {
    'sort_by': 'hot',
    'ajax': 1,
    'page': page,
}

r = scraper.request(method='get', url=url, params=params).json()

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
    listings = get_item_listings(market_url)

    item = {
        'market_hash_name': hash_name,
        'lis_skins_url': market_url,
        'item_listings': listings,
    }

    items.append(item)
    print(f'added item: {item}')
    time.sleep(1)

print(f'items on {page} page: {items}')
