from ....db.db import Database
from ..steam_api import SteamApi
import time


def refresh_info():
    """
    Add avg price and amount of sales happened last week to db
    """
    db = Database()
    steam = SteamApi()

    START_PAGE = 13400
    TOTAL_PAGES = 32000

    hash_names = db.get_hash_names()
    for start in range(START_PAGE, TOTAL_PAGES, 100):
        steam_listings = steam.search_biggest_supply_items('', start, 100, 730, 5)
        
        if 'pуб' not in steam_listings['results'][0]['sell_price_text']:
            raise Exception('Refresh cookie for steam!')

        for listing_index, listing in enumerate(steam_listings['results']):
            hash_name = listing['hash_name']

            if hash_name not in hash_names:
                continue

            steam_price = listing['sell_price']
            sale_info = steam.get_last_week_sale_info(730, hash_name, steam_price, None)
            avg_price = sale_info[2]
            total_amount = sale_info[0]
            sell_history = sale_info[4]

            url = SteamApi.get_market_url(730, hash_name)

            ts = int(time.time())

            db.add_steam_market_info(hash_name, avg_price, total_amount, url, ts, sell_history)
            print(f'[{start+listing_index}/{TOTAL_PAGES}] Added info about {hash_name} to db')

        # time.sleep(2)

if __name__ == "__main__":
    refresh_info()