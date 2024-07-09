from ....db.db import Database
from ..steam_api import SteamApi
from ..enums import Currency
import time
import argparse


"""Helpers functions"""
def get_item_current_price_v1(steam: SteamApi, hash_name: str):
    price_overview = steam.get_price_overview(730, hash_name)
    if not price_overview.get('lowest_price') and not price_overview.get('median_price'):
        return 0
    elif not price_overview.get('lowest_price'):
        print(f'Warning: no lowest_price key in price overview for {hash_name}, using median_price key')
        key = 'median_price'
    else:
        key = 'lowest_price'

    # getting rid of price suffix and converting from str to int
    current_price = int(float(price_overview[key].split(' ')[0].replace(',', '.')) * 100)
    return current_price

def get_item_current_price_v2(steam: SteamApi, hash_name: str):
    try_count = 0
    while True:
        steam_listings = steam.search(hash_name, 0, 100, 730, Currency.RUB.value)['results'] 
        steam_listings = list(filter(lambda listing: listing['hash_name'] == hash_name, steam_listings))

        if try_count >= 10:
            print(f'Tried 10 times to get current price of {hash_name} through search, probably there arent indeed listings')
            current_price = 0
            break

        # it should not be 0
        if len(steam_listings) == 0:
            try_count += 1
            print(f'no steam listings was found for {hash_name}, trying again')
            time.sleep(2)
            continue

        if 'pуб' not in steam_listings[0]['sell_price_text']:
            print('refreshing cookies...')
            steam.refresh_cookie()
            continue

        current_price = steam_listings[0]['sell_price'] 
        break

    return current_price

def get_item_sale_info_v1(steam: SteamApi, hash_name: str):
    sale_info = steam.get_price_history(730, hash_name)
    return sale_info

def get_item_sale_info_v2(steam: SteamApi, hash_name: str):
    sale_info, item_nameid = steam.get_sale_info(730, hash_name)
    return sale_info


def refresh_info(start_index: int):
    """
    Add avg price and amount of sales happened last week to db
    """
    db = Database()
    steam = SteamApi()

    TOTAL_PAGES = 32000

    hash_names = db.get_hash_names()
    hash_names = hash_names[start_index:]

    get_item_sale_info_funcs = [get_item_sale_info_v1, get_item_sale_info_v2]
    get_item_current_price_funcs = [get_item_current_price_v1, get_item_current_price_v2]
    sale_info_func_index = 0
    current_price_func_index = 0

    print('getting steam price table')
    steam_prices = steam.get_price_table(730)

    for index, hash_name in enumerate(hash_names):
        if index % 3000 == 0 and index != 0:
            print('sleeping 30 mins to prevent my ip from blocking')
            time.sleep(30 * 60)

        # get sale info
        while True:
            try:
                sale_info = get_item_sale_info_funcs[sale_info_func_index](steam, hash_name)
                break
            except Exception as e:
                print(e)
                print('switching function for getting item sale info')
                sale_info_func_index += 1
                sale_info_func_index %= len(get_item_sale_info_funcs)

        """
        I should not forget about the problem with avg price when there is a peak in price
        Such peak results in higher avg price than it actually is
        """
        last_week_avg_price = sale_info['last_week_avg_price']
        last_week_sales_count = sale_info['last_week_sales_count']
        last_month_avg_price = sale_info['last_month_avg_price']
        last_month_sales_count = sale_info['last_month_sales_count']
        sell_history = sale_info['history']

        # get current price
        if steam_prices.get(hash_name):
            current_price = steam_prices[hash_name]
        else:
            while True:
                try:
                    current_price = get_item_current_price_funcs[current_price_func_index](steam, hash_name)
                    break
                except Exception as e:
                    print(e)
                    print('switching function for getting item current price')
                    current_price_func_index += 1
                    current_price_func_index %= len(get_item_current_price_funcs)

        # if no listings were found for that item, take the last price from the graph
        if current_price == 0:
            current_price = int(float(sell_history[-1][1]) * 100)

        if last_week_avg_price == 0:
            last_week_price_change = 0
        else:
            last_week_price_change = (current_price - last_week_avg_price) / last_week_avg_price * 100

        if last_month_avg_price == 0:
            last_month_price_change = 0
        else:
            last_month_price_change = (current_price - last_month_avg_price) / last_month_avg_price * 100

        url = SteamApi.get_market_url(730, hash_name)

        ts = int(time.time())

        db.add_steam_market_info(hash_name, 
            last_week_avg_price, last_week_sales_count, last_week_price_change,
            last_month_avg_price, last_month_sales_count, last_month_price_change,
            url, ts, sell_history, 
        )
        print(f'[{start_index + index}/{TOTAL_PAGES}] Added info about {hash_name} to db')


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('start_page', 
                        help='start index for refreshing', 
                        default=0, nargs='?')
    args = parser.parse_args()
    start_page = int(args.start_page)

    refresh_info(int(args.start_page))
