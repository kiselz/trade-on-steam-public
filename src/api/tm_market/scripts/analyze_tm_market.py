from ..tm_market_api import TmMarketApi
from ...steam.steam_api import SteamApi
from ....db.db import Database
from ....browser.browser import Browser
from datetime import datetime, timedelta
from ....utils import open_json, save_json, play_coin_sound 
from typing import Callable
import sys
import time
import concurrent.futures
import copy


SUPPLY_DEMAND_INFO_FILE_PATH = 'api/tm_market/info/supply_demand.json'
FILTERED_SUPPLY_DEMAND_INFO_FILE_PATH = SUPPLY_DEMAND_INFO_FILE_PATH.replace('supply_demand', 'filtered_supply_demand') 


def collect_info():
    """
    Add to db sale info (avg price, sale rate, history, orders, url) of skins on tm market
    Sell orders are saved with asset ids to ensure the correctness of supply's calculation
    """
    
    start_time = datetime.now()
    tm_market = TmMarketApi()
    db = Database()

    START_INDEX = 0 
    hash_names = db.get_hash_names()[START_INDEX:]

    """"""
    def process_item(hash_name, index):
        history = tm_market.get_item_latest_sales('csgo', hash_name)
        last_week_history = tm_market.filter_history(history, 'week')
        if len(last_week_history) == 0:
            daily_sale_rate = tm_market_price = 0
        else:
            daily_sale_rate = tm_market.get_sales_per_day(last_week_history)
            tm_market_price = tm_market.get_avg_price(last_week_history)
        
        tm_market_url = TmMarketApi.get_market_url(730, hash_name)

        # just prices and totals (older version)
        # sell_orders = tm_market.get_item_bid_ask('csgo', hash_name)['ask']
        # with asset ids
        sell_orders = tm_market.get_item_sell_orders('csgo', hash_name, False)
        if type(sell_orders['data']) is list and len(sell_orders['data']) == 0:
            sell_orders = []
        else:
            sell_orders = sell_orders['data'][hash_name]
        
        # view_item_data = tm_market.view_item('csgo', hash_name)
        # discount = view_item_data['data']['viewItem']['ctp']

        ts = int(time.time())
        db.add_tm_market_info(
            hash_name,
            daily_sale_rate,
            tm_market_price,
            ts,
            tm_market_url,
            history,
            -1
        )
        db.add_tm_market_sell_orders(hash_name, sell_orders, ts)
        print(f'[{index+START_INDEX}] Added info about {hash_name} to db')
    """"""
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = []
        for index, hash_name in enumerate(hash_names):
            futures.append(executor.submit(process_item, hash_name, index))
            # process_item(hash_name, index)
        
    
    end_time = datetime.now()
    work_time_seconds = (end_time - start_time).total_seconds()
    work_time_hours = int(work_time_seconds / 3600) 
    work_time_minutes = int((work_time_seconds % 3600) / 60)
    work_time_seconds =  (work_time_seconds % 3600) % 60
    print(f'Method worked for {work_time_hours} hours {work_time_minutes} mins and {work_time_seconds} seconds')

def calculate_supply_asset_ids(old_sell_orders: list, sale_history: list, current_sell_orders: list,
                     max_sell_price: int) -> int:
    """
    Version with asset ids.
    The first problem is that not all items on tm have asset ids...
    
    The second problem appears when the count of items is more than 500.
    In that case new items might appear from the top (higher price), not the bottom.
    Also lost items might be not lost, they are just out of first 500 items.
    

    Calculate approximately how much new items were put on sale in time between old_sell_orders and current_sell_orders were made

    Params:
        old_sell_orders (list): past sell orders (for example 24h ago) \n FROM LOWEST PRICE TO HIGHEST
        sale_history (list): sale history during new and old sell orders were made (for example history for 24 hours) \n FROM EARLIEST TO LATEST
        current_sell_orders (list): current sell orders \n FROM LOWEST PRICE TO HIGHEST
        max_sell_price (int): upper bound of a price when a sell order is still accounted \n
    
    Expected type of params:
        sell_orders = [
            {
                'price': '4667',
                'extra': {
                    'asset': '33414304485',
                    'volume': 1,
                }
            },
            ...
        ]
        sale_history = [
            {
                'price': 5.5
                'count': 1,
            },
            ...
        ]
    
    Returns:
        supply (int): how much items were put on sale
    """

    def make_asset_price_dict(data: list):
        """
        Take a list of format described above and turn it into a dictionary
        with an asset id as a key
        """
        data_dict = {}
        for entry in data:
            print(entry)
            price = int(entry['price'])
            asset_id = entry['extra']['asset']
            # volume usually equals 1
            volume = entry['extra']['volume']
            
            if asset_id not in data_dict:
                data_dict[asset_id] = {
                    'price': price,
                    'count': volume,
                }
            else:
                print(f'wtf asset ids are not unique')
        return data_dict

    # asset -> price + count
    old_orders_dict = make_asset_price_dict(old_sell_orders)
    curr_orders_dict = make_asset_price_dict(current_sell_orders)

    lost_items_count = 0
    remained_items_count = 0
    new_items_count = 0

    for asset_id in old_orders_dict:
        if asset_id not in curr_orders_dict:
            lost_items_count += 1
        else:
            remained_items_count += 1
    for asset_id in curr_orders_dict:
        if asset_id not in old_orders_dict:
            new_items_count += 1
    
    return new_items_count 

def calculate_supply_order_ids(old_sell_orders: list, sale_history: list, current_sell_orders: list,
                     max_sell_price: int) -> int:
    """
    Version with order ids.
    
    The first inaccuracy appears when the count of items is more than 500 (the same as with asset ids).
    In that case new items might appear from the top (higher price), not the bottom.
    Also lost items might be not lost, they are just out of first 500 items.
    
    The second inaccuracy happens when someone stopped selling items but then put them on sale once again.
    In that case order ids will be new and they will be counted as new items.
    In case when someone changes item's prices or stops selling and start selling, order's ids remain the same. 

    Calculate approximately how much new items were put on sale in time between old_sell_orders and current_sell_orders were made

    Params:
        old_sell_orders (list): past sell orders (for example 24h ago) \n FROM LOWEST PRICE TO HIGHEST
        sale_history (list): sale history during new and old sell orders were made (for example history for 24 hours) \n FROM EARLIEST TO LATEST
        current_sell_orders (list): current sell orders \n FROM LOWEST PRICE TO HIGHEST
        max_sell_price (int): upper bound of a price when a sell order is still accounted \n
    
    Expected type of params:
        sell_orders = [
            {
                'id': 5043578067,
                'price': '4667',
                'extra': {
                    ...
                }
            },
            ...
        ]
        sale_history = [
            {
                'price': 5.5
                'count': 1,
            },
            ...
        ]
    
    Returns:
        supply (int): how much items were put on sale
    """

    def make_order_id_price_dict(data: list):
        """
        Take a list of format described above and turn it into a dictionary
        with an order id as a key
        """
        data_dict = {}
        for entry in data:
            price = int(entry['price'])
            order_id = entry['id']
            # volume usually equals 1
            volume = entry['extra']['volume']
            
            if order_id not in data_dict:
                data_dict[order_id] = {
                    'price': price,
                    'count': volume,
                }
            else:
                print(f'wtf order ids are not unique')
        return data_dict

    # asset -> price + count
    old_orders_dict = make_order_id_price_dict(old_sell_orders)
    curr_orders_dict = make_order_id_price_dict(current_sell_orders)

    lost_items_count = 0
    remained_items_count = 0
    new_items_count = 0

    for order_id in old_orders_dict:
        if order_id not in curr_orders_dict:
            lost_items_count += 1
        else:
            remained_items_count += 1
    for order_id in curr_orders_dict:
        if order_id not in old_orders_dict:
            new_items_count += 1
    
    return new_items_count 

def calculate_supply_sell_orders_count(old_sell_orders: list, sale_history: list, new_sell_orders: list,
                                       max_sell_order_price: int):
    """
    Calculate how much new items was added simply by counting a number of sell orders
    """
    old_supply = len(old_sell_orders)
    new_supply = len(new_sell_orders)
    demand = len(sale_history)
    return new_supply - old_supply

def get_market_supply_demand(calc_supply_functions: list[Callable], version_names: list[str],
                             version_sorting_key: str):
    """
    Get for all skins on tm market their supply and demand

    Params:
        `include_item_conditions (function)`: 
            function that takes an entry and returns whether to include the entry in the output
    """

    db = Database()
    hash_names = db.get_hash_names()
    tm = TmMarketApi()

    supply_demand_info = []
    for index, hash_name in enumerate(hash_names):
        # if hash_name != 'Glock-18 | Ironwork (Well-Worn)':
        #     continue
        
        tm_market_url = TmMarketApi.get_market_url(730, hash_name)
        steam_market_url = SteamApi.get_market_url(730, hash_name)

        history = db.get_tm_sell_history(hash_name)
        sell_orders = db.get_tm_sell_orders(hash_name)
        tm_avg_price = db.get_tm_avg_price(hash_name)
        tm_discount = db.get_tm_discount(hash_name)
        daily_sale_rate = db.get_tm_last_week_daily_sale_rate(hash_name)
        steam_avg_price = db.get_steam_last_week_avg_price(hash_name)

        if len(history) == 0:
            print(f'[{index}] No sale history available: [{hash_name}]')
            continue
        if len(sell_orders) == 0:
            print(f'[{index}] No sell orders available: [{hash_name}]')
            continue
        elif len(sell_orders) == 1:
            print(f'[{index}] Only 1 sell order is available: [{hash_name}]')
            continue

        supplies = []
        dates = []
        price_changes = []
        no_history = ''
        supply_count_inaccuracy = ''
        for day in (1, 3, 7):
            supplies.append({})
            price_changes.append(None)

            # check if there are not enough sell orders entries in db 
            # for the given period of days 
            if len(sell_orders) < day + 1:
                for name in version_names:
                    supplies[-1][name] = 0
                dates.append('')
                continue
            new_ts = sell_orders[-1]['ts']
            new_sell_orders = sell_orders[-1]['sell_orders']
            old_ts = sell_orders[-day-1]['ts']
            old_sell_orders = sell_orders[-day-1]['sell_orders']

            if (len(new_sell_orders) == 500) or len(old_sell_orders) == 500 and supply_count_inaccuracy == '':
               supply_count_inaccuracy = f'500 or more items' 

            if history[-1]['time'] > old_ts:
                no_history += f'Not enough history for {day}-day period; '
            filtered_history = tm.filter_history(history, 'timestamp', new_ts, old_ts)
            
            for supply_func_index, calc_supply_func in enumerate(calc_supply_functions):
                supply = calc_supply_func(old_sell_orders, filtered_history, new_sell_orders, tm_avg_price)
                supplies[-1][version_names[supply_func_index]] = supply
            
            
            old_lowest_price = int(old_sell_orders[0]['price']) if len(old_sell_orders) > 0 else 0
            new_lowest_price = int(new_sell_orders[0]['price']) if len(new_sell_orders) > 0 else 0
            if old_lowest_price == 0:
                price_change = None
            else:
                price_change = ((new_lowest_price - old_lowest_price) / old_lowest_price) * 100
            
            # happens when new lowest price equals 0
            # if price_change == -100:
                # print(f'wtf -100% price chaange: {new_lowest_price} / {old_lowest_price} = {new_lowest_price/old_lowest_price}')
            price_changes[-1] = price_change

            start_date = datetime.fromtimestamp(old_ts)
            end_date = datetime.fromtimestamp(new_ts)

            date_str_format = '{day:0>2}/{month:0>2}/{year} {hours:0>2}:{min:0>2}'
            start_date_str = date_str_format.format(day=start_date.day, 
                                     month=start_date.month, 
                                     year=start_date.year,
                                     hours=start_date.hour,
                                     min=start_date.minute),
            end_date_str = date_str_format.format(day=end_date.day, 
                                     month=end_date.month, 
                                     year=end_date.year,
                                     hours=end_date.hour,
                                     min=end_date.minute),

            dates.append(f'{start_date_str} – {end_date_str}')

        """
        price_changes = [0, 0, 0]
        new_sell_orders = sell_orders[-1]['sell_orders']
        if steam_avg_price is not None and steam_avg_price != 0:
            for i, day in enumerate((1, 3, 7)):
                diff = int(daily_sale_rate * day - supplies[i]['order_ids_count'])
                if diff < 0:
                    continue
                new_sell_orders = new_sell_orders[diff:]
                if len(new_sell_orders) == 0:
                    price_changes[i] = 999
                    continue
                lowest_price = int(new_sell_orders[0]['price'])
                relative_to_steam = (lowest_price - steam_avg_price) / steam_avg_price * 100
                price_changes[i] = relative_to_steam
        """
        info = {
            'market_hash_name': hash_name,
            'tm_market_url': tm_market_url,
            'steam_market_url': steam_market_url,
            'steam_last_week_avg_price': steam_avg_price,
            'tm_last_week_avg_price': tm_avg_price,
            'daily_sale_rate': daily_sale_rate,
            'discount': tm_discount,
            'dates_24h': dates[0], 
            'price_change_24h': price_changes[0],
            'supply_24h': supplies[0],
            'dates_72h': dates[1], 
            'price_change_72h': price_changes[1],
            'supply_72h': supplies[1],
            'dates_7d': dates[2], 
            'price_change_7d': price_changes[2],
            'supply_7d': supplies[2],
            'description': no_history + supply_count_inaccuracy,
        }
        print(f'[{index}] Added supply demand info: [{hash_name}]')
        supply_demand_info.append(info)

    save_json(supply_demand_info, SUPPLY_DEMAND_INFO_FILE_PATH)
    # save_json(supply_demand_info, 'api/tm_market/info/supply_demand.json')

def filter_supply_demand(include_item_conditions: Callable):
    supply_demand_info = open_json(SUPPLY_DEMAND_INFO_FILE_PATH)
    filtered_supply_demand_info = []

    for entry in supply_demand_info:
        if include_item_conditions(entry):
            filtered_supply_demand_info.append(entry)
    
    filtered_supply_demand_info.sort(key=lambda info: info['price_change_7d'], reverse=True)
    save_json(filtered_supply_demand_info, FILTERED_SUPPLY_DEMAND_INFO_FILE_PATH) 

def calculate_linear_regression(x, y):
    """
    Determine b0, b1 from the formula Y = b1 * X + b0
    """
    n = len(x)
    # normalizing
    try:
        x = list(map(lambda xi: (xi - min(x)) / (max(x) - min(x)), x))
    except ZeroDivisionError as e:
        print(e)
        return None

    x_y_product = list(map(lambda x, y: x * y, x, y))
    x_y_product_sum = sum(x_y_product)
    x_sum = sum(x)
    y_sum = sum(y)
    
    x_squares = list(map(lambda x: x * x, x))
    x_squares_sum = sum(x_squares)
    x_sum_square = x_sum * x_sum

    try:
        b1 = (n * x_y_product_sum - x_sum * y_sum) / (n * x_squares_sum - x_sum_square)
        b0 = (y_sum - b1 * x_sum) / n
        return b0, b1
    except ZeroDivisionError as e:
        print(e)
        return None


def choose_items_to_buy(version_name: str, start_index = 0):
    """
    Problems:
    When an item is sold rarely, bottom in the price can result to a negative linear coefficient,
    while the price is clearly going upwards 
    And vice versa - peak in the price -> positive linear coeff -> the price is actually going down

    """
    supply_demand_info = open_json(FILTERED_SUPPLY_DEMAND_INFO_FILE_PATH.format(version=version_name))
    items_count = len(supply_demand_info) 

    chosen_items = []

    steam = SteamApi() 
    db = Database()

    for index, item in enumerate(supply_demand_info[start_index:]):
        hash_name = item['market_hash_name']

        # if hash_name != 'Dual Berettas | Balance (Minimal Wear)':
        #     continue

        steam_sale_info = steam.get_last_week_sale_info(730, hash_name, 99999999999, None)[3]
        current_date = datetime.now()
        three_days_ago_date = current_date - timedelta(days=3)
        last_3days_steam_sales = list(filter(
            lambda sale: 
                datetime.strptime(sale[0], '%b %d %Y %H: +0').timestamp() >= three_days_ago_date.timestamp(),
                steam_sale_info
        ))
        steam_sales_x = list(map(
            lambda sale: datetime.strptime(sale[0], '%b %d %Y %H: +0').timestamp(),
            last_3days_steam_sales
        ))
        steam_sales_y = list(map(
            lambda sale: sale[1],
            last_3days_steam_sales
        ))

        if len(steam_sales_x) == 0:
            print(f'[{index + start_index}/{items_count}] {hash_name}: No sales for the last 3 days in steam')
            continue
        steam_sales_coeffs = calculate_linear_regression(steam_sales_x, steam_sales_y)
        if steam_sales_coeffs is None:
            print(f'[{index + start_index}/{items_count}] {hash_name}: Calculating steam\'s linear coeffs did not succeed\n' + \
                  f'x: {steam_sales_x}\ny: {steam_sales_y}')
            continue

        tm_sell_history = db.get_tm_sell_history(hash_name)
        last_3days_tm_sales = list(filter(
            lambda sale:
                three_days_ago_date.timestamp() <= sale['time'],
                tm_sell_history
        ))
        tm_sales_x = list(map(
            lambda sale: sale['time'],
            last_3days_tm_sales
        ))
        tm_sales_y = list(map(
            lambda sale: sale['price'],
            last_3days_tm_sales
        ))

        # print(f'steam x: {steam_sales_x}')
        # print(f'steam y: {steam_sales_y}')
        # print(f'tm x: {tm_sales_x}')
        # print(f'tm y: {tm_sales_y}')
        if len(tm_sales_x) == 0:
            print(f'[{index + start_index}/{items_count}] {hash_name}: No sales for the last 3 days in tm')
            continue
        tm_sales_coeffs = calculate_linear_regression(tm_sales_x, tm_sales_y)
        if tm_sales_coeffs is None:
            print(f'[{index + start_index}/{items_count}] {hash_name}: Calculating tm\'s linear coeffs did not succeed\n' + \
                  f'x: {tm_sales_x}\ny: {tm_sales_y}')
            continue

        item['steam_coeff'] = steam_sales_coeffs[1]
        item['tm_coeff'] = tm_sales_coeffs[1]

        print(f'[{index + start_index + 1}/{items_count}] {hash_name}: steam coef = {steam_sales_coeffs[1]}, tm coef = {tm_sales_coeffs[1]}')
        print('--------')

        if steam_sales_coeffs[1] <= 0:
            print('Check this item...') 
            print(hash_name)
            print('--------')
            # play_coin_sound()

            chosen_items.append(item)
            save_json(chosen_items, 'api/tm_market/info/chosen_items.json')
        
        time.sleep(5)

def get_price_changes():
    """
    Based on diff between supply and demand of items get the price in the future

    """
    supply_demand = open_json('api/tm_market/info/supply_demand.json')
 
    supply_demand = list(filter(lambda entry: entry['supply_72h'] < 0, supply_demand))

    price_changes = []
    db = Database()
    for entry in supply_demand:
        sell_orders = db.get_tm_sell_orders(entry['market_hash_name'])
        last_sell_orders = sell_orders[-1]['sell_orders']
        if len(last_sell_orders) == 0:
            continue

        sell_orders_24h = buy_from_sell_orders(last_sell_orders, -entry['supply_24h'])
        if len(sell_orders_24h) == 0:
            price_change_24h = -1
        else:
            price_change_24h = sell_orders_24h[0]['price'] - last_sell_orders[0]['price']
        
        sell_orders_72h = buy_from_sell_orders(last_sell_orders, -entry['supply_72h'])
        if len(sell_orders_72h) == 0:
            price_change_72h = -1
        else:
            price_change_72h = sell_orders_72h[0]['price'] - last_sell_orders[0]['price']

        sell_orders_7d = buy_from_sell_orders(last_sell_orders, -entry['supply_7d'])
        if len(sell_orders_7d) == 0:
            price_change_7d = -1
        else:
            price_change_7d = sell_orders_7d[0]['price'] - last_sell_orders[0]['price']

        price_changes.append(entry)
        price_changes[-1]['price_change_24h'] = price_change_24h
        price_changes[-1]['price_change_72h'] = price_change_72h
        price_changes[-1]['price_change_7d'] = price_change_7d
    price_changes.sort(key=lambda entry: entry['price_change_7d'],)
    save_json(price_changes, 'api/tm_market/info/price_changes.json')


def buy_from_sell_orders(sell_orders: list, buy_amount: int) -> list:
    """
    'Buy' from the given sell_orders and get the result
    """
    lindex = 0

    new_sell_orders = copy.deepcopy(sell_orders)

    while buy_amount > 0:
        if lindex == len(new_sell_orders):
            break
        
        if new_sell_orders[lindex]['total'] <= buy_amount:
            buy_amount -= new_sell_orders[lindex]['total']
            lindex += 1
        else:
            new_sell_orders[lindex]['total'] -= buy_amount
            buy_amount = 0
    
    return new_sell_orders[lindex:]

if __name__ == "__main__":
    collect_info()

    include_item_conditions = lambda entry:  \
                             ('Sticker' not in entry['market_hash_name']) and \
                             (entry['daily_sale_rate'] >= 5) and \
                             (entry['tm_last_week_avg_price'] >= 5000) and \
                             (entry['tm_last_week_avg_price'] <= 100000) and \
                             ('500' not in entry['description']) and \
                             ('Not enough' not in entry['description']) and \
                             (entry['price_change_7d'] is not None and entry['price_change_7d'] <= -10) and \
                             (entry['daily_sale_rate'] * 7 > entry['supply_7d']['order_ids_count'] * 2) # and \

    # get_market_supply_demand([calculate_supply_order_ids, ], 
                            #  ['order_ids_count',], 'order_ids_count')
    # filter_supply_demand(include_item_conditions)

    # choose_items_to_buy('items_count', 0)
    # get_price_changes()