from ....db.db import Database
from ..steam_api import SteamApi
import time


def refresh_info():
    """
    Add avg price and amount of sales happened last week to db
    """
    db = Database()
    steam = SteamApi()

    START_INDEX = 5000

    hash_names = db.get_hash_names()[START_INDEX:]
    names_count = len(hash_names) + START_INDEX
    for index, hash_name in enumerate(hash_names):
        while True:
            steam_search = steam.search(hash_name, 0, 100, 730, 5)
            if steam_search['total_count'] > 0:
                break
            time.sleep(3)

        steam_listing = steam_search['results'][0]
        if 'pуб' not in steam_listing['sell_price_text']:
            print('Refresh cookie for steam')
            break
        
        steam_price = steam_listing['sell_price']
        sale_info = steam.get_last_week_sale_info(730, hash_name, steam_price, None)
        avg_price = sale_info[2]
        total_amount = sale_info[0]
        
        url = SteamApi.get_market_url(730, hash_name)

        ts = int(time.time())

        db.add_steam_market_info(hash_name, avg_price, total_amount, url, ts)
        print(f'[{index+START_INDEX}/{names_count-1}] Added info about {hash_name} to db')

        time.sleep(5)

if __name__ == "__main__":
    refresh_info()