import src.utils as utils
import traceback
from src.db.db import Database
from src.api.steam.steam_api import SteamApi
from src.api.tm_market.tm_market_api import TmMarketApi
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timedelta

db = Database()
steam = SteamApi()


def calculate_history_roi_for_item(index: int, hash_name: str) -> list:
    """
    Calculate rois (tm -> steam) for the given item over the available history
    """
    global db, steam

    steam_history = db.get_steam_sell_history(hash_name)
    before_db_call_dt = datetime.now()
    all_sell_orders = db.get_tm_sell_orders(hash_name, count=999999)
    after_db_call_dt = datetime.now()
    call_duration = after_db_call_dt - before_db_call_dt
    call_duration_seconds = (call_duration).total_seconds()
    print(f'[{index}] duration of calling of db: {call_duration_seconds} seconds')

    if len(all_sell_orders) == 0:
        return []
    curr_ts = all_sell_orders[0]['ts']
    curr_dt = datetime.fromtimestamp(curr_ts)
    last_ts = all_sell_orders[-1]['ts']
    tradeban_ago_dt = datetime.fromtimestamp(curr_ts)
    rois = []

    while tradeban_ago_dt.timestamp() > last_ts:
        tradeban_ago_dt = curr_dt - timedelta(days=8)
        tradeban_forward_dt = curr_dt + timedelta(days=8)
        curr_tm_orders = list(filter(lambda entry: entry['ts'] >= tradeban_ago_dt.timestamp() and entry['ts'] <= curr_dt.timestamp(), all_sell_orders))
        lowest_prices = list(map(lambda entry: entry['sell_orders'][0]['price'], curr_tm_orders))
        tm_avg_price = sum(lowest_prices) / len(lowest_prices) if len(curr_tm_orders) != 0 else 0

        steam_filtered_history = steam.filter_history(steam_history, 'timestamp', 
                                                      int(curr_dt.timestamp()), int(tradeban_forward_dt.timestamp()))
        steam_price_total = 0
        steam_volume_total = 0
        for sale in steam_filtered_history:
            volume = int(sale[2])
            steam_volume_total += volume
            steam_price_total += sale[1] * 100 * volume
        steam_avg_price = steam_price_total / steam_volume_total if steam_volume_total != 0 else 0
        steam_avg_price = SteamApi.get_seller_receive_price(steam_avg_price)

        roi = (steam_avg_price - tm_avg_price) / tm_avg_price if steam_avg_price != 0 and tm_avg_price != 0 else 0
        buy_period = f'{tradeban_ago_dt.day}/{tradeban_ago_dt.month}/{tradeban_ago_dt.year} - {curr_dt.day}/{curr_dt.month}/{curr_dt.year}'
        sell_period = f'{curr_dt.day}/{curr_dt.month}/{curr_dt.year} - {tradeban_forward_dt.day}/{tradeban_forward_dt.month}/{tradeban_forward_dt.year}'
        dt_str = f'buy: {buy_period} ; sell: {sell_period}'
        rois.append((roi, dt_str))

        curr_dt -= timedelta(days=8)
    print(f'[{index}] calculated rois for {hash_name}')
    return rois


def calculate_history_rois_v1():
    """
    CalculatSe rois (tm -> steam) for all items over the available history
    Takes really long  time becuase every call to db takes from 10 to 40 seconds for a single item...
    """
    hash_names = db.get_hash_names()
    futures = []
    items_info = []
    try:
        with ProcessPoolExecutor(max_workers=4) as executor:
            for index, hash_name in enumerate(hash_names):
                future = executor.submit(calculate_history_roi_for_item, index, hash_name)
                futures.append(future)
                items_info.append({
                    'hash_name': hash_name,
                    'steam_url': SteamApi.get_market_url(730, hash_name),
                    'tm_url': TmMarketApi.get_market_url(730, hash_name),
                })

        for index, future in enumerate(as_completed(futures)):
            try:
                rois = future.result()
            except Exception as e:
                rois = []
                items_info[index]['error'] = str(e)
                traceback.print_exc()

            print(f'rois for {index}: {rois}')
            items_info[index]['rois'] = rois
            rois = list(map(lambda entry: entry[0], rois))
            avg_roi = sum(rois) / len(rois) if len(rois) != 0 else 0
            items_info[index]['avg_roi'] = avg_roi
    except (Exception, KeyboardInterrupt) as e:
        traceback.print_exc()

    print(f'done, saved the info to api/tm_market/info/tm_steam_roi_history.json')
    utils.save_json(items_info, 'api/tm_market/info/tm_steam_roi_history.json')

def calculate_history_rois_v2():
    """
    """
    db = Database()
    steam = SteamApi()
    now = datetime.now()
    curr_dt = datetime(year=2024, month=10, day=8)
    tradeban_ago_dt = curr_dt - timedelta(days=8)
    tradeban_forward_dt = curr_dt + timedelta(days=8)
    steam_history_cache = {}
    
    items_info = {}

    while tradeban_forward_dt < now:
        curr_period = f'{tradeban_ago_dt.day}/{tradeban_ago_dt.month}/{tradeban_ago_dt.year} - {tradeban_forward_dt.day}/{tradeban_forward_dt.month}/{tradeban_forward_dt.year}'
        print(f'current period: {curr_period}')
        all_tm_orders = db.get_all_tm_sell_orders(int(tradeban_ago_dt.timestamp()), int(curr_dt.timestamp()))

        for hash_name in all_tm_orders:
            if steam_history_cache.get(hash_name) is None:
                steam_history = db.get_steam_sell_history(hash_name)
                if steam_history is None:
                    steam_history = []
                steam_history_cache[hash_name] = steam_history
            steam_history = steam_history_cache[hash_name]
            steam_filtered_history = steam.filter_history(steam_history, 'timestamp', int(curr_dt.timestamp()), int(tradeban_forward_dt.timestamp()))

            if items_info.get(hash_name) is None:
                items_info[hash_name] = {
                        'hash_name': hash_name,
                        'steam_url': SteamApi.get_market_url(730, hash_name),
                        'tm_url': TmMarketApi.get_market_url(730, hash_name),
                        'rois': [],
                }
            
            steam_price_total = 0
            steam_volume_total = 0
            for sale in steam_filtered_history:
                volume = int(sale[2])
                steam_volume_total += volume
                steam_price_total += sale[1] * 100 * volume
            steam_avg_price = steam_price_total / steam_volume_total if steam_volume_total != 0 else 0
            steam_avg_price = SteamApi.get_seller_receive_price(steam_avg_price)

            hash_name_orders = all_tm_orders[hash_name]['sell_orders']
            lowest_prices = list(map(lambda entry: entry[0]['price'], hash_name_orders))
            tm_avg_price = sum(lowest_prices) / len(lowest_prices) if len(hash_name_orders) != 0 else 0

            roi = (steam_avg_price - tm_avg_price) / tm_avg_price * 100 if steam_avg_price != 0 and tm_avg_price != 0 else 0
            buy_period = f'{tradeban_ago_dt.day}/{tradeban_ago_dt.month}/{tradeban_ago_dt.year} - {curr_dt.day}/{curr_dt.month}/{curr_dt.year}'
            sell_period = f'{curr_dt.day}/{curr_dt.month}/{curr_dt.year} - {tradeban_forward_dt.day}/{tradeban_forward_dt.month}/{tradeban_forward_dt.year}'
            dt_str = f'buy: {buy_period} ; sell: {sell_period}'

            items_info[hash_name]['rois'].append((roi, dt_str))

        curr_dt += timedelta(days=8)
        tradeban_ago_dt += timedelta(days=8)
        tradeban_forward_dt += timedelta(days=8)

    for hash_name, entry in items_info.items():
        rois = list(map(lambda entry: entry[0], entry['rois']))
        non_null_rois = list(filter(lambda roi: roi > 0, rois))
        avg_roi = sum(non_null_rois) / len(non_null_rois) if len(non_null_rois) != 0 else 0
        entry['avg_roi'] = avg_roi

    print(f'done, saved the info to api/tm_market/info/tm_steam_roi_history.json')
    utils.save_json(items_info, 'api/tm_market/info/tm_steam_roi_history.json')

def sort_tm_steam_roi_history():
    history_dict = utils.open_json('api/tm_market/info/tm_steam_roi_history.json')
    history_arr = []
    for hash_name, entry in history_dict.items():
        history_arr.append(entry)
    history_arr.sort(key=lambda entry: entry['avg_roi'], reverse=True)
    print(f'done, saved the info to api/tm_market/info/sorted_tm_steam_roi_history.json')
    utils.save_json(history_arr, 'api/tm_market/info/sorted_tm_steam_roi_history.json')

def filter_tm_steam_roi_history():
    history_arr = utils.open_json('api/tm_market/info/sorted_tm_steam_roi_history.json')

    def each_entry_more_than(arr: list, x: float):
        for entry in arr:
            if entry[0] < x:
                return False
        return True
    def at_least_one_entry_more_than(arr: list, x: float):
        for entry in arr:
            if entry[0] >= x:
                return True
        return False
    def each_entry_less_than(arr: list, x: float):
        for entry in arr:
            if entry[0] > x:
                return False
        return True
    def each_entry_not_equal(arr: list, x: float):
        for entry in arr:
            if entry[0] == x:
                return False
        return True
    
    include_item_conditions = lambda entry: each_entry_less_than(entry['rois'], 2)
    filtered_history = list(filter(include_item_conditions, history_arr))
    include_item_conditions = lambda entry: at_least_one_entry_more_than(entry['rois'], 0.3)
    filtered_history = list(filter(include_item_conditions, filtered_history))
    include_item_conditions = lambda entry: each_entry_not_equal(entry['rois'], 0)
    filtered_history = list(filter(include_item_conditions, filtered_history))

    print(f'done, saved the info to api/tm_market/info/filtered_tm_steam_roi_history')
    utils.save_json(filtered_history, 'api/tm_market/info/filtered_tm_steam_roi_history.json')


def find_items_for_steam_selling():
    pass

if __name__ == '__main__':
    # find_items_for_steam_selling()
    # calculate_history_rois_v1()
    # calculate_history_rois_v2()
    # sort_tm_steam_roi_history()
    filter_tm_steam_roi_history()
