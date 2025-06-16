from ....db.db import Database
from ..steam_api import SteamApi
from ..enums import Currency
from ..exceptions import TooMuchRequestsException
from ....utils import measure_time
from datetime import datetime
from typing import Optional
from .find_good_items import main as find_good_items_main
import time
import argparse
import traceback
import concurrent.futures
import math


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
def start_threads(max_workers: int, start_index: int, end_index: Optional[int]):
    db = Database()
    hash_names = db.get_hash_names()
    if end_index is not None:
        hash_names = hash_names[start_index:end_index]
    else:
        hash_names = hash_names[start_index:]
    print(f'len of hash names: {len(hash_names)}')
    worker_hash_names_count = math.ceil(len(hash_names) / max_workers)

    steam = SteamApi()
    # steam_prices = steam.get_price_table(730)
    steam_prices = {}

    futures = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        for worker_index in range(max_workers):
            # creating an array of hash names that the worker needs to refresh
            start_hash_name_index = worker_index * worker_hash_names_count
            end_hash_name_index = (worker_index + 1) * worker_hash_names_count
            print(f'worker index: {worker_index}, start index: {start_hash_name_index}, end index: {end_hash_name_index}')
            worker_hash_names = hash_names[start_hash_name_index:end_hash_name_index]

            # 1st worker - 1st proxy, 2nd worker - 2nd proxy and so on
            steam = SteamApi(use_proxy_handler=True)
            for _ in range(worker_index):
                steam.set_new_proxies()

            future = executor.submit(refresh_info_worker, 
                                     worker_index, 
                                     worker_hash_names,
                                     steam,
                                     steam_prices,
                                     db)
            futures.append(future)
            time.sleep(5)

def refresh_info_worker(worker_index: int, hash_names: list,
                        steam: SteamApi, steam_prices: dict[str, int], 
                        db: Database):
    for index, hash_name in enumerate(hash_names):
        current_price = steam_prices.get(hash_name)
        to_next_item = False
        try_count = 0
        while True:
            try:
                sale_info = get_item_sale_info_v2(steam, hash_name)
                break
            except TooMuchRequestsException as e:
                traceback.print_exc()
                print(f'Worker {worker_index}: too much requests to steam, changing proxy')
                steam.set_new_proxies()
                # sale_info_func_index += 1
                # sale_info_func_index %= len(get_item_sale_info_funcs)
                # current_price_func_index += 1
                # current_price_func_index %= len(get_item_current_price_funcs)
                try_count += 1
            except Exception as e:
                traceback.print_exc()
                time.sleep(5)
                # to_next_item = True
                break

        if to_next_item:
            continue

        if not sale_info.get('history'):
            print(f'Worker {worker_index} [{index}/{len(hash_names)}] Didn\'t get any sale info for {hash_name}, skipping it')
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
        if current_price == 0 or current_price is None:
            if len(sell_history) > 0:
                current_price = int(float(sell_history[-1][1]) * 100)
            else:
                current_price = 0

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

        print(f'Worker {worker_index} [{index}/{len(hash_names)-1}] Added info about {hash_name} to db')
        # time.sleep(1)

def refresh_not_updated_items():
    db = Database()
    hash_names = db.get_hash_names()
    now = datetime.now()
    hash_names_to_update = []
    for index, hash_name in enumerate(hash_names):
        steam_info = db.get_steam_market_info(hash_name, False)
        if steam_info is None:
            print(f'wtf steam info is none {hash_name}')
            hash_names_to_update.append(hash_name)
            continue

        last_updated_ts = steam_info[4]
        last_updated_dt = datetime.fromtimestamp(last_updated_ts)
        if last_updated_dt.day == now.day:
            print(f'no need to update {hash_name}')
            continue
        hash_names_to_update.append(hash_name)
        
    steam = SteamApi(use_proxy_handler=True)
    refresh_info_worker(0, hash_names_to_update, steam, {}, db)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('start_index', 
                        help='start index for refreshing', 
                        default=0, nargs='?')
    parser.add_argument('end_index', 
                        help='end index for refreshing', 
                        default=None, nargs='?')
    args = parser.parse_args()
    start_index = int(args.start_index)
    end_index = int(args.end_index) if args.end_index is not None else None
    # print(f'start index: {start_index}')
    # print(f'end index: {end_index}')

    s = SteamApi()
    # if s.get_balance() < 500000:
    #     print('Refreshing db only when balance is more than 5000 rub')
    #     exit(1)
    
    start_threads(4, start_index, end_index)
    # find_good_items_main()
