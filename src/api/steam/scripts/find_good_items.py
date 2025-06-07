from ....db.db import Database
from ...tm_market.tm_market_api import TmMarketApi
from ...steam.steam_api import SteamApi
from datetime import datetime, timedelta
from ....utils import save_json, open_json, get_last_modification_date
from ..enums import AppIds
from typing import Optional
import concurrent.futures


def process_item(index: int, hash_name: str, app_id: int,
                 tm_sell_history: list | None = None,
                 tm_: TmMarketApi | None = None,
                 steam_: SteamApi | None = None,
                 db_: Database | None = None):
    global db, tm, steam

    if db_ is not None:
        db = db_
    if tm_ is not None:
        tm = tm_
    if steam_ is not None:
        steam = steam_

    steam_market_info = db.get_steam_market_info(hash_name)
    if steam_market_info is None:
        print(f'[{index}/{len(hash_names)-1}] No steam sell history for {hash_name}')
        return
        
    steam_sell_history = steam_market_info[5]      
    if steam_sell_history is None:
        print(f'[{index}/{len(hash_names)-1}] No steam sell history for {hash_name}')
        return
    
    steam_last_week_avg_price = steam_market_info[1]

    if tm_sell_history is None:
        tm_market_info = db.get_tm_market_info(hash_name)
        if tm_market_info is None:
            print(f'[{index}/{len(hash_names)-1}] No tm market info for {hash_name}')
            return

        tm_sell_history = tm_market_info[1]
        tm_last_week_daily_sale_rate = tm_market_info[4]
        tm_last_month_daily_sale_rate = -1
    else:
        filtered_tm_sell_history = tm.filter_history(tm_sell_history, 'week')
        tm_last_week_daily_sale_rate = tm.get_sales_per_day(filtered_tm_sell_history, 7)
        filtered_tm_sell_history = tm.filter_history(tm_sell_history, 'month')
        tm_last_month_daily_sale_rate = tm.get_sales_per_day(filtered_tm_sell_history, 7)

    tm_last_week_avg_price = None

    if len(tm_sell_history) == 0:
        print(f'[{index}] No tm sell history for {hash_name}')
        return
    if type(tm_sell_history) == str:
        print(f'hash name: {hash_name}')
        print(f'tm sell history is str, wtf: {tm_sell_history}')
        return


    tm_url = TmMarketApi.get_market_url(app_id, hash_name)
    steam_url = SteamApi.get_market_url(app_id, hash_name)

    item_info = {
        'hash_name': hash_name,
        'steam_url': steam_url,
        'steam_last_week_avg_price': steam_last_week_avg_price,
        'tm_url': tm_url,
        'tm_last_week_avg_price': tm_last_week_avg_price,
        'tm_last_week_daily_sale_rate': tm_last_week_daily_sale_rate,
        'tm_last_month_daily_sale_rate': tm_last_month_daily_sale_rate,
        'roi': [],
        'tm_weekly_avg_prices': []
    }

    week_delta = timedelta(days=7)
    start_date = datetime.fromtimestamp(tm_sell_history[-1]['time']) # 'lowest' timestamp
    end_date = datetime.fromtimestamp(tm_sell_history[0]['time']) # 'highest' timestamp
    while start_date <= end_date:
        next_week_date = start_date + week_delta
        last_week_date = start_date - week_delta

        # calculate tm avg price
        filtered_tm_sell_history = tm.filter_history(tm_sell_history, 'timestamp', next_week_date.timestamp(), start_date.timestamp())
        # print(f'tm sell history: {filtered_tm_sell_history}')
        avg_tm_price = 0
        for sale in filtered_tm_sell_history:
            avg_tm_price += int(sale['price'] * 100)
        
        if len(filtered_tm_sell_history) != 0:
            avg_tm_price /= len(filtered_tm_sell_history)
        # avg_tm_price = TmMarketApi.get_price_with_fee(avg_tm_price)
        tm_last_week_avg_price = avg_tm_price
        # print(f'avg tm price = {avg_tm_price}')

        # calculate steam avg price
        # filtered_steam_sell_history = steam.filter_history(steam_sell_history, 'timestamp', last_week_date.timestamp(), start_date.timestamp())
        filtered_steam_sell_history = steam.filter_history(steam_sell_history, 'timestamp', start_date.timestamp(), next_week_date.timestamp())
        # print(f'steam sell history: {filteed_steam_sell_history}')

        steam_price_total = 0
        steam_volume_total = 0
        for sale in filtered_steam_sell_history:
            volume = int(sale[2])
            steam_volume_total += volume
            steam_price_total += sale[1] * 100 * volume
        
        if steam_volume_total != 0:
            avg_steam_price = steam_price_total / steam_volume_total
        else:
            avg_steam_price = 0

        if avg_steam_price != 0:
            roi = (avg_tm_price - avg_steam_price) / avg_steam_price * 100
        else:
            roi = 0

        item_info['roi'].append(roi)
        item_info['tm_weekly_avg_prices'].append(avg_tm_price)
        # item_info['roi'].append((str(start_date), str(next_week_date), avg_steam_price, avg_tm_price, roi))
        start_date += week_delta

    if len(item_info['roi']) != 0:
        avg_roi = sum(item_info['roi']) / len(item_info['roi'])
    else:
        avg_roi = 0
    item_info['avg_roi'] = avg_roi
    print(f'[{index}] Added info about {hash_name}')
    return item_info


def init_process():
    global db, steam, tm, hash_names
    db = Database()
    steam = SteamApi(refresh_cookies=False)
    tm = TmMarketApi()
    hash_names = db.get_hash_names()

def get_items_roi_history(app_id: int):
    """
    This method assumes that steam and tm market data are up to date
    """
    print('getting items roi history')


    # segmentation fault happens when using 2 or more threads
    # the reason is the exact same reference to db
    db = Database()
    hash_names = db.get_hash_names()
    futures = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=4, initializer=init_process) as executor:
        for index, hash_name in enumerate(hash_names):
            futures.append(executor.submit(process_item, index, hash_name, app_id))
            #futures.append(executor.submit(test, index, hash_name))
            #process_item(index, hash_name)

    """
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = []
        for index, hash_name in enumerate(hash_names):
            futures.append(executor.submit(process_item, index, hash_name))
            # delete threads from queue in order terminate all threads after KeyboardInterrupt
            # see here for more info:
            # https://stackoverflow.com/questions/49992329/the-workers-in-threadpoolexecutor-is-not-really-daemon
            #keys = list(concurrent.futures.thread._threads_queues.keys())
            #for key in keys:
            #    del concurrent.futures.thread._threads_queues[key]
            #process_item(index, hash_name)
    """

    items_info = []
    # wait for all thread to finish
    for future in concurrent.futures.as_completed(futures):
        res = future.result()
        if res is None:
            continue
        items_info.append(res)
        #print(f'exc: {future.exception()}')

    items_info.sort(key=lambda info: info['avg_roi'], reverse=True)
    print('Done, saving data to api/steam/info/items_roi_history.json')
    save_json(items_info, 'api/steam/info/items_roi_history.json')

def filter_items_roi_history(filter_item_conditions):
    good_items = open_json('api/steam/info/items_roi_history.json')
    filtered_good_items = list(filter(filter_item_conditions, good_items))
    print('Filtered items roi history saved to api/steam/info/filtered_items_roi_history.json')
    save_json(filtered_good_items, 'api/steam/info/filtered_items_roi_history.json')
 

def find_good_items(initial_items: Optional[dict] = None):
    """
    Find good items that are worth buying for selling on tm market \n
    I'm assuming all data in db are up-to-date \n

    The functions looks for items that have low supply on tm market and are falling on both steam and tm \n

    :param int balance: current balance on steam in kopecks \n
    :param int app_id: items of which game should be found \n
    """
    db = Database()
    tm_market = TmMarketApi(create_cloud_scraper=True)
    steam = SteamApi()

    if initial_items is None:
        print('Getting all falling items (it should take some time)')
        initial_items = db.get_items('falling')

    # modif_date = get_last_modification_date('src/api/steam/info/items_roi_history.json')
    # print(f'item roi history last modification date: {modif_date}')
    # items_roi_history = open_json('api/steam/info/items_roi_history.json')
    # hash_name -> history of roi
    # items_roi_history_dict = {
    #         entry['hash_name']: {'roi': entry['roi']} for entry in items_roi_history
    # }

    # add roi history to items
    # falling_items = {
    #     hash_name: {**entry, **items_roi_history_dict[hash_name]}
    #     for hash_name, entry in falling_items.items()
    #     if hash_name in items_roi_history_dict
    # } 

    print('calculating price changes on tm market')
    for hash_name, entry in initial_items.items():
        # del entry['tm_market_sell_orders']

        sale_history = db.get_tm_sell_history(hash_name)
        last_week_sale_history = tm_market.filter_history(sale_history, 'week')
        last_week_avg_price = 0
        total_sold_price = 0
        total_sold_amount = 0
        for history_entry in last_week_sale_history:
            total_sold_price += history_entry['price'] * 100 * history_entry['count']
            total_sold_amount += history_entry['count']

        if total_sold_amount == 0:
            last_week_avg_price = 0
            last_week_price_change = 0
        else:
            last_week_avg_price = total_sold_price / total_sold_amount
            last_week_price_change = last_week_sale_history[0]['price'] * 100 - last_week_avg_price 
            last_week_price_change /= last_week_avg_price
            last_week_price_change *= 100

        entry['tm_market_last_week_price_change'] = last_week_price_change

    for hash_name, entry in initial_items.items():
        date = datetime.fromtimestamp(entry['tm_market_last_updated'])
        entry['tm_market_last_updated']  = str(date)

    save_json(initial_items, 'api/steam/info/all_falling_items.json')

    """
    the goal is to make sure that an item is 'not so often' sold on tm market,
    is 'drastically' falling on steam and there aren't 'so many' orders on tm
    also the item had to have a price peak in the past 

    the practice showed that this is a good sign of a future price rise
    """

    # print(f'len of falling items: {len(falling_items)}')

    include_item_conditions = lambda entry: entry['tm_market_daily_sale_rate'] >= 5 and \
                                            entry['steam_market_last_week_avg_price'] >= 5000 and \
                                            entry['steam_market_last_week_avg_price'] <= 1000000 and \
                                            entry['steam_market_last_month_sale_amount'] <= 3000 and \
                                            entry['tm_market_supply_24h'] is not None and \
                                            entry['tm_market_supply_72h'] is not None and \
                                            entry['tm_market_supply_7d'] is not None and \
                                            entry['tm_market_supply_24h'] <= 0 and \
                                            entry['tm_market_supply_72h'] <= 0 and \
                                            entry['tm_market_supply_7d'] <= 0 and \
                                            entry['steam_market_last_month_price_change'] <= 2 and \
                                            not entry['tm_market_supply_count_inaccuracy']
                                            # (entry['tm_market_daily_sale_rate'] * 7 > entry['tm_market_supply_7d'] * 2) and \
                                            # entry['tm_market_supply_7d'] >= 0 and \
                                            # entry['tm_market_supply_72h'] >= 0 and \
                                            # entry['tm_market_supply_24h'] >= 0 and \
                                            # len(entry['roi']) >= 1 and \
                                            # entry['roi'][-1] < 0
                                            # entry['tm_market_daily_sale_rate'] <= 10  and \
                                            # (entry['roi'][-1] < 0 and entry['roi'][-2] < 0 and \
                                            # entry['roi'][-3] < 0 and entry['roi'][-4] < 0) and \
                                            # has_positive_roi(entry['roi'])
    
    initial_items = {
                    hash_name: entry for hash_name, entry in initial_items.items() \
                    if include_item_conditions(entry)
    } 
    # print(f'len of falling items: {len(falling_items)}')

    falling_items_list = []
    for hash_name, entry in initial_items.items():
       falling_items_list.append(entry)

    # print(f'len of falling items list: {len(falling_items_list)}')

    # falling_items_list = list(filter(lambda entry: entry['tm_market_last_week_price_change'] <= 2, falling_items_list))
    falling_items_list.sort(key=lambda entry: entry['tm_market_supply_72h'])

    # print(len(falling_items_list))

    
    # ensure that this item was profitable at some point in the past
    # otherwise the program will output an item which is always not profitable
    # like this one: StatTrak™ Glock-18 | Water Elemental (Minimal Wear)
    def has_positive_roi(item_info: dict):
        hash_name = item_info['market_hash_name']
        history = tm_market.get_item_latest_sales('csgo', hash_name)    

        now = datetime.now()
        now_ts = int(now.timestamp())
        end_date = now - timedelta(days=180)
        end_ts = int(end_date.timestamp())
        history = tm_market.filter_history(history, 'timestamp', now_ts, end_ts)
        sum_of_prices = sum(list(map(lambda entry: entry['price'] * 100, history)))
        avg_price = sum_of_prices / len(history) if len(history) != 0 else 0
        item_info['tm_market_avg_price'] = avg_price
        
        item_info_ = process_item(-1, hash_name, 730, history, tm_market, steam, db)
        if item_info_ is None:
            return False
        is_posivitive_roi = [roi >= 0 for roi in item_info_['roi']]
        item_info['roi'] = item_info_['roi']
        item_info['tm_weekly_avg_prices'] = item_info_['tm_weekly_avg_prices']
        item_info['tm_last_month_daily_sale_rate'] = item_info_['tm_last_month_daily_sale_rate']
        return True in is_posivitive_roi

    falling_items_list = list(filter(has_positive_roi, falling_items_list))
    # print(len(falling_items_list))

    def has_bad_roi_last_month(entry: dict):
        return len(entry['roi']) >= 4 and \
               (entry['roi'][-1] < 0 and entry['roi'][-2] < 0 and \
               entry['roi'][-3] < 0 and entry['roi'][-4] < 0)
    falling_items_list = list(filter(has_bad_roi_last_month, falling_items_list))

    # i dont need items that 'peaked' in last 2 months
    # item_info should contain already avg price for the last 6 months ('tm_weekly_avg_prices' and 'tm_market_avg_price' keys)
    def not_recently_peaked(item_info: dict):
        diffs = [price - item_info['tm_market_avg_price'] for price in item_info['tm_weekly_avg_prices']]
        # print(f'last diffs: {diffs[-1]}, {diffs[-2]}, {diffs[-3]}, {diffs[-4]}')
        return len(item_info['tm_weekly_avg_prices']) >= 8 and \
               diffs[-1] < 0 and diffs[-2] < 0 and \
               diffs[-3] < 0 and diffs[-4] < 0 and \
               diffs[-5] < 0 and diffs[-6] < 0 and \
               diffs[-7] < 0 and diffs[-8] < 0
    falling_items_list = list(filter(not_recently_peaked, falling_items_list))
    # print(len(falling_items_list))
    
    # i dont want recently released items as they will undoubtedly decrease in the price
    def not_new_item(item_info: dict):
        global db, steam
        steam_history = db.get_steam_sell_history(item_info['market_hash_name'])
        release_date = steam.get_item_release_date(AppIds.CSGO, item_info['market_hash_name'], steam_history)
        now = datetime.now()

        return (now - release_date).days >= 180
    falling_items_list = list(filter(not_new_item, falling_items_list))
    # print(len(falling_items_list))
    
    print('done, saving data to api/steam/info/falling_items.json')
    save_json(falling_items_list, 'api/steam/info/falling_items.json')


def find_good_items_from_low_valued_skins():
    low_valued_skins = open_json('api/steam/info/low_valued_skins.json')

    db = Database()
    # transform into a compatible format...
    initial_items = {}
    for skin in low_valued_skins:
        hash_name = skin['Hash_name']
        steam_market_info = db.get_steam_market_info(hash_name)
        tm_market_info = db.get_tm_market_info(hash_name)

        if tm_market_info is None:
            print(f'no tm market info for {hash_name}')
            continue
        if steam_market_info is None:
            print(f'no steam market info for {hash_name}')
            continue

        initial_items[hash_name] = {}
        initial_items[hash_name]['market_hash_name'] = hash_name

        initial_items[hash_name]['steam_market_url'] = steam_market_info[3] 
        initial_items[hash_name]['steam_market_last_week_avg_price'] = steam_market_info[1]
        initial_items[hash_name]['steam_market_last_week_sale_amount'] = steam_market_info[2]
        initial_items[hash_name]['steam_market_last_week_price_change'] = steam_market_info[6]
        initial_items[hash_name]['steam_market_last_month_avg_price'] = steam_market_info[7]
        initial_items[hash_name]['steam_market_last_month_sale_amount'] = steam_market_info[8]
        initial_items[hash_name]['steam_market_last_month_price_change'] = steam_market_info[9]

        initial_items[hash_name]['tm_market_url'] = tm_market_info[5]
        initial_items[hash_name]['tm_market_daily_sale_rate'] = tm_market_info[3]
        initial_items[hash_name]['tm_market_supply_24h'] = tm_market_info[7]
        initial_items[hash_name]['tm_market_supply_72h'] = tm_market_info[8]
        initial_items[hash_name]['tm_market_supply_7d'] = tm_market_info[9]
        initial_items[hash_name]['tm_market_dates_24h'] = tm_market_info[10]
        initial_items[hash_name]['tm_market_dates_72h'] = tm_market_info[11]
        initial_items[hash_name]['tm_market_dates_7d'] = tm_market_info[12]
        initial_items[hash_name]['tm_market_supply_count_inaccuracy'] = tm_market_info[13]
        initial_items[hash_name]['tm_market_last_updated'] = tm_market_info[2]

    find_good_items(initial_items)

def main():
    # get_items_roi_history(730)
    # find_good_items()
    find_good_items_from_low_valued_skins()


if __name__ == "__main__":
    main()

    """
    week_count = 5
    filter_item_conditions = lambda item: item['avg_roi'] <= 500 and \
                                          item['tm_last_week_daily_sale_rate'] >= 5 and \
                                          item['tm_last_week_avg_price'] >= 1000 and \
                                          item['avg_roi'] >= -3
    filter_items_roi_history(filter_item_conditions)
    """
    # find_raising_items()
