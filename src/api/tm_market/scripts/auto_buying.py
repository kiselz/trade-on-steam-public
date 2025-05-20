from ..tm_market_api import TmMarketApi
from ...steam.steam_api import SteamApi
from ...steam.scripts.auto_selling import relist_steam_sell_orders
from ...steam.enums import AppIds, Currency
from ....db.db import Database
from ....utils import *
from ...steam.csgo_inventory_manager import CsgoInventoryManager
from datetime import datetime, timedelta
from pathlib import Path
import time
import argparse
import os
import psutil

# how much (maximum) does it take for confirmator to create a new listing
CONFIRMATOR_CHECK_PAUSE_SEC = 60

def buy_profit_items(app_id: AppIds, min_roi: float, balance_threshold: int = 10000, min_item_price: int = 500,
                     min_last_month_sales_count: int = 300):
    """
    Buy profit items to sell on steam
    """
    
    PAUSE_SECONDS = 5 * 60

    steam = SteamApi()
    csgo_inventory_manager = CsgoInventoryManager('chatthong')
    tm = TmMarketApi()
    balance = tm.get_balance()

    if balance < balance_threshold:
        print(f'current balance: {balance}, minimal balance for buying: {balance_threshold}')
        return

    steam_sale_info_cache: dict[str, dict] = {}

    total_spent_balance = 0

    bought_hash_names = set()
    sell_listings = steam.get_my_sell_listings()
    for listing in sell_listings:
        bought_hash_names.add(listing['hash_name'])

    inventory = steam.get_user_inventory(app_id.value, 2)
    for hash_name in inventory:
        if hash_name == 'app_id' or hash_name == 'context_id':
            continue
        bought_hash_names.add(hash_name)
    
    steam_price_table = steam.get_price_table(app_id.value)

    try_count = 0
    while balance >= balance_threshold:
        print(f'Current balance: {balance}')

        if try_count % 10 == 0 and try_count != 0:
            steam_price_table = steam.get_price_table(app_id.value)

        tm_items_arr = tm.get_item_prices(app_id.name.lower(), 'RUB')['items']
        tm_price_table = {item['market_hash_name']: int(float(item['price']) * 100) for item in tm_items_arr}
        roi_table = {}

        for hash_name, tm_price in tm_price_table.items():
            if hash_name not in steam_price_table:
                continue
            
            steam_price = steam_price_table[hash_name]
            steam_price = SteamApi.get_seller_receive_price(steam_price)
            roi = (steam_price - tm_price) / tm_price * 100
            roi_table[hash_name] = roi
        
        # items that cost less than a current balance and roi of these items is more than min roi
        roi_table = {key: roi_table[key] for key in roi_table 
                     if roi_table[key] >= min_roi and tm_price_table[key] <= balance and tm_price_table[key] >= min_item_price}
        print(f'Count of potentially good items: {len(roi_table)}')

        full_inventory = False
        for hash_name, roi in roi_table.items():
            if balance < balance_threshold:
                break

            if hash_name in bought_hash_names:
                continue

            if hash_name in steam_sale_info_cache:
                steam_sale_info = steam_sale_info_cache.get(hash_name)
            else:
                steam_sale_info = steam.get_sale_info(app_id.value, hash_name)
                steam_sale_info_cache[hash_name] = steam_sale_info

            tm_orders = tm.get_item_listings(app_id.value, hash_name)

            if steam_sale_info is None:
                print(f'[{hash_name}]: no steam sale info, skipping')
                continue

            last_month_avg_price = SteamApi.get_seller_receive_price(steam_sale_info['last_month_avg_price'])
            last_month_sale_count = steam_sale_info['last_month_sales_count']
            tm_price = tm_price_table[hash_name]
            last_month_roi = (last_month_avg_price - tm_price) / tm_price * 100
            steam_price = steam_price_table[hash_name]
            steam_price = SteamApi.get_seller_receive_price(steam_price)


            if len(steam_sale_info['history']) == 0:
                release_datetime = datetime.now()
            else:
                release_datetime = steam.get_item_release_date(app_id, hash_name, steam_sale_info['history'])
            now_datetime = datetime.now()

            # filter orders whoose roi is greater or equal than min_roi
            tm_orders = list(filter(
                lambda order: order['price'] != 0 and ((last_month_avg_price - order['price']) / order['price'] * 100 >= min_roi), 
                tm_orders))
            
            buy_count = int(steam_sale_info['last_month_sales_count'] / 30)

            if last_month_avg_price < steam_price or \
                last_month_sale_count < min_last_month_sales_count or len(tm_orders) == 0 or \
                last_month_roi < min_roi or \
                (now_datetime - release_datetime).days < 180:
                print(f'Not buying {hash_name}')
                continue

            bought_hash_names.add(hash_name)
            index = 0
            to_break = False
            while buy_count > 0 and index < len(tm_orders) and balance >= balance_threshold: 
                curr_buy_count = min(tm_orders[index]['is_tradable_amount'], buy_count)
                curr_price = tm_orders[index]['price']
                curr_buy_count = min(curr_buy_count, int(balance / curr_price))
                if curr_buy_count == 0:
                    break

                print(f'Buying {hash_name}: {curr_buy_count}x')
                for _ in range(curr_buy_count):
                    r = tm.buy_item(app_id, hash_name, curr_price)
                    if r['success'] or r['code'] != 21:
                        # we don't care if error code is not 21
                        continue

                    # from now on r['code'] = 21 and r['success'] = False
                    print(f'Inventory is full, putting recently bought items into caskets')
                    putted_count = csgo_inventory_manager.put_recently_bought_items_into_caskets()
                    if putted_count == 0:
                        print(f'Failed to put recently bought items into caskets. Not enough space in inventory and in caskets')
                        full_inventory = True
                        break

                if full_inventory:
                    break

                balance -= curr_price * curr_buy_count
                total_spent_balance += curr_price * curr_buy_count
                buy_count -= curr_buy_count
                index += 1

            if full_inventory:
                break

            print(f'Total spent balance: {total_spent_balance}')

        if balance < balance_threshold or full_inventory:
            break

        print(f'Sleeping for {PAUSE_SECONDS} seconds')
        time.sleep(PAUSE_SECONDS)
        balance = tm.get_balance()
        try_count += 1
    
    item_ids = []
    inventory = steam.get_user_inventory(app_id.value, 2)
    for hash_name in bought_hash_names:
        item_ids.extend(inventory[hash_name]['ids'])
    putted_count = csgo_inventory_manager.put_items_into_caskets(item_ids)


def relist_steam_sell_orders_new(app_id: AppIds, min_roi: float):
    # Check if another instance is already running
    curr_process = psutil.Process()
    curr_pid = curr_process.pid
    curr_cmdline = curr_process.cmdline()
    print('curr cmdline:', curr_cmdline)
    for process in psutil.process_iter(['cmdline', 'pid']):
        cmdline = process.info['cmdline']
        pid = process.info['pid']
        if pid != curr_pid and 'src.api.tm_market.scripts.auto_buying' in cmdline and 'relist' in cmdline:
            print('pid:', pid)
            print('cmdline:', cmdline)
            print("Another instance of steam relisting script is already running. Exiting...")
            return

    try:
        tm = TmMarketApi()
        # getting buy prices from tm market
        end_date = datetime.now()
        start_date = end_date - timedelta(days=21)

        buy_prices = tm.get_buy_prices(app_id, start_date, end_date)
        relist_steam_sell_orders(app_id, min_roi, buy_prices)
    except (Exception, KeyboardInterrupt) as e:
        print(f"Error occurred: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Auto buying and relisting bought items on steam')
    parser.add_argument('mode', choices=['buy', 'relist'], help='Operation mode: buy or relist bought items on steam')
    parser.add_argument('--min-roi', type=float, default=35., help='Minimum ROI percentage (default: 35%)')
    
    args = parser.parse_args()
    
    if args.mode == 'buy':
        buy_profit_items(AppIds.CSGO, args.min_roi)
    elif args.mode == 'relist':
        relist_steam_sell_orders_new(AppIds.CSGO, args.min_roi)
