import traceback
from ...steam.enums.enums import AppIds, Currency
from ..tm_market_api import TmMarketApi
from .analyze_tm_market import calculate_supply_order_ids, calculate_supply_asset_ids
from ....db.db import Database
from datetime import datetime
from ....utils import save_memory_dump
import argparse
import time


def refresh_db(start_index: int):
    """
    Add to db sale info (avg price, sale rate, history, orders, url) of skins on tm market
    Sell orders are saved with asset ids to ensure the correctness of supply's calculation
    """
    
    start_time = datetime.now()
    tm_market = TmMarketApi(create_cloud_scraper=True)
    db = Database()
    
    start_time = datetime.now()

    # print('Getting all tm sell orders from db (it should take some time)')
    # db_all_sell_orders = db.get_all_tm_sell_orders()
    
    print(f'Getting all offers on tm market')
    tm_offer_keys_mapping, tm_offers = tm_market.get_all_offers(AppIds.CSGO, Currency.USD)
    
    print('Calculating item supplies')
    for hash_name, offers in tm_offers.items():
        # transform offers (list) to dict with keys
        offers = list(map(lambda offer: {tm_offer_keys_mapping[index]: value for index, value in enumerate(offer)}, offers))
        supplies = [-1, -1, -1]
        dates = ['', '', '']
    
        old_orders = db.get_tm_sell_orders(hash_name, 7)
        if len(old_orders) == 0:
            db.add_tm_market_supply_info(hash_name, supplies[0], supplies[1], supplies[2],
                                     dates[0], dates[1], dates[2], False)
            continue
    
        old_orders_ids = list(map(lambda orders: orders['sell_orders_id'], old_orders))
        old_offers = db.get_tm_sell_orders_by_ids(old_orders_ids)
        old_timestamps = list(map(lambda order: order['ts'], old_orders))
    
        for day_index, day_offset in enumerate([1, 3, 7]):
            if len(old_offers) < day_offset:
                break
            old_orders = old_offers[day_offset-1]
            supply = calculate_supply_order_ids(old_orders, offers)
            supplies[day_index] = supply
    
            old_ts = old_timestamps[day_offset-1]
            old_datetime = datetime.fromtimestamp(old_ts)
            curr_datetime = datetime.now()
    
            dates[day_index] = f'{old_datetime.date()} – {curr_datetime.date()}'
    
        db.add_tm_market_supply_info(hash_name, supplies[0], supplies[1], supplies[2],
                                     dates[0], dates[1], dates[2], False)
    
    print('Saving sell orders')
    min_prices = {}
    for hash_name, offers in tm_offers.items():
        curr_datetime = datetime.now()
        ts = int(curr_datetime.timestamp())
    
        offers = list(map(lambda offer: {tm_offer_keys_mapping[index]: value for index, value in enumerate(offer)}, offers))
        offers.sort(key=lambda offer: offer['price'])
        db.add_tm_market_sell_orders(hash_name, offers, ts)
    
        min_prices[hash_name] = offers[0]['price']

    # print('before realing memory')
    # input('press enter to continue')
    # release the memory
    tm_offers.clear()
    del tm_offers
    # print('after realing memory')
    # input('press enter to continue')
    
    dumped_memory = False
    print('Saving tm sell history')
    hash_names = db.get_hash_names()
    for index, hash_name in enumerate(hash_names):
        history = tm_market.get_item_sales(AppIds.CSGO.value, hash_name)
        if len(history) == 0:
            print(f'[{index + 1}/{len(hash_names)}] No history for {hash_name}')
            continue

        # last_month_history = tm_market.filter_history(history, 'month')
        if len(history) == 0:
            daily_sell_rate = 0
        else:
            daily_sell_rate = tm_market.get_sales_per_day(history, 30)

        tm_url = TmMarketApi.get_market_url(AppIds.CSGO.value, hash_name)
    
        # print(f'hash name = {hash_name}, daily sell rate = {daily_sell_rate}')

        if hash_name in min_prices:
            sell_price = min_prices.get(hash_name)
        else:
            sell_orders = tm_market.get_item_sell_orders(AppIds.CSGO.name.lower(), hash_name)
            sell_price = sell_orders[0]['price']
    
        curr_datetime = datetime.now()
        ts = int(curr_datetime.timestamp())
    
        try:
            db.add_tm_market_info(hash_name, daily_sell_rate, sell_price, ts, tm_url, sell_history=history)
        except Exception:
            traceback.print_exc()
            print(f'hash name = {hash_name}')
            print(f'daily sell rate = {daily_sell_rate}')
            print(f'sell price = {sell_price}')
            print(f'ts = {ts}')


        if not dumped_memory:
            save_memory_dump(locals())
            dumped_memory = True

        print(f'[{index + 1}/{len(hash_names)}] Added the information about {hash_name} to db')

    end_time = datetime.now()
    work_time_seconds = (end_time - start_time).total_seconds()
    work_time_hours = int(work_time_seconds / 3600) 
    work_time_minutes = int((work_time_seconds % 3600) / 60)
    work_time_seconds =  (work_time_seconds % 3600) % 60
    print(f'Method worked for {work_time_hours} hours {work_time_minutes} mins and {work_time_seconds} seconds')


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('start_index', 
                        help='start index for refreshing', 
                        default=0, nargs='?')
    args = parser.parse_args()
    start_index = int(args.start_index)
    refresh_db(start_index)
