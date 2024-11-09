from ....db.db import Database
from ..steam_api import SteamApi
from ..enums import Currency
from ..exceptions import TooMuchRequestsException
from ....utils import measure_time
from datetime import datetime
import time
import argparse
import traceback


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

        if try_count >= 2:
            print(f'Tried 2 times to get current price of {hash_name} through search, probably there arent indeed listings')
            current_price = 0
            break
        # it should not be 0
        if len(steam_listings) == 0:
            try_count += 1
            print(f'no steam listings was found for {hash_name}, trying again')
            time.sleep(2)
            continue

        if 'руб' not in steam_listings[0]['sell_price_text']:
            print('refreshing cookies...')
            steam.refresh_cookie(True)
            continue

        current_price = steam_listings[0]['sell_price'] 
        break
    return current_price

def get_item_sale_info_v1(steam: SteamApi, hash_name: str):
    sale_info = steam.get_price_history(730, hash_name)
    return sale_info

def get_item_sale_info_v2(steam: SteamApi, hash_name: str):
    sale_info = steam.get_sale_info(730, hash_name)
    return sale_info


@measure_time
def refresh_info(start_index: int, end_index: int | None = None):
    """
    Add avg price and amount of sales happened last week to db
    """
    db = Database()
    steam = SteamApi(use_proxy_handler=True, force_refresh_cookies=False)

    hash_names = db.get_hash_names()
    hash_names = hash_names[start_index:end_index]
    total_pages = len(hash_names) + start_index

    get_item_sale_info_funcs = [get_item_sale_info_v1, get_item_sale_info_v2]
    get_item_current_price_funcs = [get_item_current_price_v2,]
    sale_info_func_index = 0
    current_price_func_index = 0

    print('getting steam price table')
    steam_prices = steam.get_price_table(730)
    steam_prices = {}

    for index, hash_name in enumerate(hash_names):
        # get current price
        current_price = steam_prices.get(hash_name)

        to_next_item = False
        # get sale info
        try_count = 0
        while True:
            if try_count >= steam.proxies_handler.proxies_count:
                print('sleep for 60 minutes')
                time.sleep(60 * 60)
                try_count = 0
            try:
                sale_info = get_item_sale_info_funcs[sale_info_func_index](steam, hash_name)
                if current_price is None:
                    current_price = get_item_current_price_funcs[current_price_func_index](steam, hash_name)
                break
            except TooMuchRequestsException as e:
                traceback.print_exc()
                print('switching steam api proxies')
                steam.set_new_proxies()
                sale_info_func_index += 1
                sale_info_func_index %= len(get_item_sale_info_funcs)
                current_price_func_index += 1
                current_price_func_index %= len(get_item_current_price_funcs)
                try_count += 1
            except Exception as e:
                traceback.print_exc()
                to_next_item = True
                break

        if to_next_item:
            continue

        if not sale_info.get('history'):
            print(f'[{start_index + index}/{total_pages}] Didn\'t get any sale info for {hash_name}, skipping it')
            continue

        """
        I should not forget about the problem with avg price when there is a peak in price
        Such peak results in higher avg price than it actually is
        """
        last_week_avg_price = sale_info['last_week_avg_price']
        last_week_sales_count = sale_info['last_week_sales_count']
        last_month_avg_price = sale_info['last_month_avg_price']
        last_month_sales_count = sale_info['last_month_sales_count']
        sell_history = sale_info['history']

        # if no listings were found for that item, take the last price from the graph
        if current_price == 0:
            if len(sell_history) > 0:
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

        try:
            db.add_steam_market_info(hash_name, 
            last_week_avg_price, last_week_sales_count, last_week_price_change,
            last_month_avg_price, last_month_sales_count, last_month_price_change,
            url, ts, sell_history, 
        )
        except Exception:
            traceback.print_exc()
            print(f'hash name: {hash_name}')
            print(f'last week avg price: {last_week_avg_price}')
            print(f'last week sales count: {last_week_sales_count}')
            print(f'last week price change: {last_week_price_change}')
            print(f'last month avg price: {last_week_avg_price}')
            print(f'last month sales count: {last_month_sales_count}')
            print(f'last month price change: {last_month_price_change}')
            print(f'url: {url}')
            print(f'ts: {ts}')
            print(f'sell history: {sell_history}')

        print(f'[{start_index + index}/{total_pages}] Added info about {hash_name} to db')
        time.sleep(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('start_index', 
                        help='start index for refreshing', 
                        default=0, nargs='?')
    parser.add_argument('end_index', 
                        help='index index for refreshing', 
                        default=None, nargs='?')
    args = parser.parse_args()
    start_index = int(args.start_index)
    end_index = int(args.end_index) if args.end_index is not None else None

    refresh_info(start_index, end_index)
