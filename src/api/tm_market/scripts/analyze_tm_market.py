from ..tm_market_api import TmMarketApi
from ....db.db import Database
from ....browser.browser import Browser
from datetime import datetime
from ....utils import open_json, save_json
import sys
import time
import concurrent.futures
import copy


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
        
        tm_market_url = TmMarketApi.get_market_url('csgo', hash_name)

        # just prices and totals (older version)
        # sell_orders = tm_market.get_item_bid_ask('csgo', hash_name)['ask']
        # with asset ids
        sell_orders = tm_market.get_item_sell_orders('csgo', hash_name, False)
        if type(sell_orders['data']) is list and len(sell_orders['data']) == 0:
            sell_orders = []
        else:
            sell_orders = sell_orders['data'][hash_name]

        ts = int(time.time())
        db.add_tm_market_info(
            hash_name,
            daily_sale_rate,
            tm_market_price,
            ts,
            tm_market_url,
            history
        )
        db.add_tm_market_sell_orders(hash_name, sell_orders, ts)
        print(f'[{index+START_INDEX}] Added info about {hash_name} to db')
    """"""
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = []
        for index, hash_name in enumerate(hash_names):
            futures.append(executor.submit(process_item, hash_name, index))
        
    
    end_time = datetime.now()
    work_time_seconds = (end_time - start_time).total_seconds()
    work_time_hours = int(work_time_seconds / 3600) 
    work_time_minutes = int((work_time_seconds % 3600) / 60)
    work_time_seconds =  (work_time_seconds % 3600) % 60
    print(f'Method worked for {work_time_hours} hours {work_time_minutes} mins and {work_time_seconds} seconds')

def calculate_supply(old_sell_orders: list, sale_history: list, current_sell_orders: list,
                     max_sell_price: int) -> int:
    """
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
    # these key should contain price & count entries for asset_ids
    # that were not found based on the sale history
    old_orders_dict['unknown'] = {}
    curr_orders_dict = make_asset_price_dict(current_sell_orders)

    # price -> total
    history_dict = {}
    for entry in sale_history:
        price = int(entry['price'] * 100)
        if price not in history_dict:
            history_dict[price] = entry['count']
        else:
            history_dict[price] += entry['count']
    
    
    for price in history_dict:
        found_asset_id = None
        for asset_id, entry in old_orders_dict.values():
            if entry['price'] == price:
                entry['volume'] -= 1
                found_asset_id = asset_id
                break
        if found_asset_id is not None:
            if old_orders_dict[found_asset_id]['volume'] == 0:
                del old_orders_dict[found_asset_id]
        else:
            # corresponding asset id to that price was not found
            # but some item with some asset id was sold at this price
            if price in old_orders_dict['unknown']:
                old_orders_dict['unknown'][price] += 1
            else:
                old_orders_dict['unknown'][price] = 1
    
    supply = sum(old_orders_dict['unknown'].values())
    for asset_id, entry in old_orders_dict.items():
        if asset_id in curr_orders_dict:
            # general case, usually volume equals 1
            total_1 = old_orders_dict[asset_id]['volume']
            total_2 = curr_orders_dict[asset_id]['volume']

            if total_1 <= total_2:
                supply += total_2 - total_1
            else:
                # i guess someone just stopped selling
                pass
        else:
            # this case is counted in old_orders_dict['unknown']
            pass
    
    for asset_id, entry in curr_orders_dict.items():
        if asset_id not in old_orders_dict:
            supply += entry['volume']
        else:
            # this case is already counted in the above cycle
            pass
    
    return supply


def get_market_supply_demand():
    """
    Get for all skins on tm market their supply and demand
    """

    db = Database()
    hash_names = db.get_hash_names()
    tm = TmMarketApi()

    supply_demand_info = []
    for index, hash_name in enumerate(hash_names):
        if hash_name != 'Glock-18 | Ironwork (Well-Worn)':
            continue
        
        url = TmMarketApi.get_market_url('csgo', hash_name)

        history = db.get_tm_sell_history(hash_name)
        sell_orders = db.get_tm_sell_orders(hash_name)
        tm_avg_price = db.get_tm_avg_price(hash_name)

        if len(history) == 0:
            print(f'[{index}] No sale history available: [{hash_name}]')
            continue

        if len(sell_orders) == 0:
            print(f'[{index}] No sell orders available: [{hash_name}]')
            continue
        elif len(sell_orders) == 1:
            print(f'[{index}] Only 1 sell order is available: [{hash_name}]')
            continue

        old_ts = sell_orders[-2]['ts']
        old_sell_orders = sell_orders[0]['sell_orders']
        new_ts = sell_orders[-1]['ts']
        new_sell_orders = sell_orders[-1]['sell_orders']
        
        filtered_history = tm.filter_history(history, 'timestamp', new_ts, old_ts)
        
        supply = calculate_supply(old_sell_orders, filtered_history, new_sell_orders, tm_avg_price)
        demand = len(filtered_history)
        diff = supply - demand

        start_date = datetime.fromtimestamp(old_ts)
        end_date = datetime.fromtimestamp(new_ts)

        date_str = '{day:0>2}/{month:0>2}/{year} {hours:0>2}:{min:0>2}'

        info = {
            'market_hash_name': hash_name,
            'url': url,
            'supply': supply,
            'demand': demand,
            'diff': diff,
            'start': date_str.format(day=start_date.day, 
                                     month=start_date.month, 
                                     year=start_date.year,
                                     hours=start_date.hour,
                                     min=start_date.minute),
            'end': date_str.format(day=end_date.day, 
                                     month=end_date.month, 
                                     year=end_date.year,
                                     hours=end_date.hour,
                                     min=end_date.minute),
        }
        # print(f'[{index}] Added supply demand info: [{hash_name}]')
        
        supply_demand_info.append(info)
        supply_demand_info.sort(key=lambda info: info['diff'])
        save_json(supply_demand_info, 'api/tm_market/info/supply_demand_da.json')

    # save_json(supply_demand_info, 'api/tm_market/info/supply_demand.json')

def get_price_changes():
    """
    Based on diff between supply and demand of items get the price in the future

    Attention: I expect diff happened in 1 day
    """
    supply_demand = open_json('api/tm_market/info/supply_demand.json')
 
    supply_demand = list(filter(lambda entry: entry['diff'] < 0, supply_demand))

    price_changes = []
    db = Database()
    for entry in supply_demand:
        sell_orders = db.get_tm_sell_orders(entry['market_hash_name'])
        last_sell_orders = sell_orders[-1]['sell_orders']
        if len(last_sell_orders) == 0:
            continue

        sell_orders_24h = buy_from_sell_orders(last_sell_orders, -entry['diff'])
        if len(sell_orders_24h) == 0:
            price_change_24h = -1
        else:
            price_change_24h = sell_orders_24h[0]['price'] - last_sell_orders[0]['price']
        
        sell_orders_72h = buy_from_sell_orders(last_sell_orders, -entry['diff'] * 3)
        if len(sell_orders_72h) == 0:
            price_change_72h = -1
        else:
            price_change_72h = sell_orders_72h[0]['price'] - last_sell_orders[0]['price']

        sell_orders_7d = buy_from_sell_orders(last_sell_orders, -entry['diff'] * 7)
        if len(sell_orders_7d) == 0:
            price_change_7d = -1
        else:
            price_change_7d = sell_orders_7d[0]['price'] - last_sell_orders[0]['price']

        price_changes.append(entry)
        price_changes[-1]['price_change_24h'] = price_change_24h
        price_changes[-1]['price_change_72h'] = price_change_72h
        price_changes[-1]['price_change_7d'] = price_change_7d
    price_changes.sort(key=lambda entry: entry['price_change_24h'], reverse=True)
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
    # collect_info()
    get_market_supply_demand()
    # get_price_changes()