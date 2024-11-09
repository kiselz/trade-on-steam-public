from ..tm_market_api import TmMarketApi
from ...steam.enums import AppIds
from threading import Thread
import time


def seach_for_float(hash_name: str, max_price: int, 
                    min_float: float, max_float: float, 
                    buy_amount: int, track_id: str):
    """
    Search for specific float of the item and buy if the price is less or equal than given 

    Params:
        `hash_name (str)`: market hash name \n
        `max_price (int)`: max price for buying IN KOPECKS \n
        `min_float (float)`: minimum searched float \n
        `max_float (float)`: max searched float \n
        `buy_amount (int)`: how much to buy \n
        `track_id` (str)`: id for tracking buying info \n
    """
    
    bought_amount = 0
    tm_market = TmMarketApi()
    while True:
        sell_orders = tm_market.get_item_sell_orders('csgo', hash_name, False)
        for sell_order in sell_orders['data'][hash_name]:
            price = int(sell_order['price'])
            if price > max_price:
                break
            
            if sell_order['extra'].get('float') is None:
                continue
            
            float_ = float(sell_order['extra']['float'])
            item_id = sell_order['id']
            if float_ >= min_float and float_ <= max_float:
                tm_market.buy_item(AppIds.CSGO, hash_name, price, item_id, track_id)
                bought_amount += 1
                print(f'[{hash_name}] [{bought_amount}/{buy_amount}] Bought 1 item with {float_:2} float.')

            if bought_amount == buy_amount:
                break
        if bought_amount == buy_amount:
            print(f'[{hash_name}] Work is done')
            break
        else:
            print(f'[{hash_name}] Sleeping for 5 min')
            time.sleep(5 * 60)
            
if __name__ == "__main__":
    items = [
        (
            'P250 | Re.built (Field-Tested)', 600, 0.0, 0.2, 10, 'good-floats',
        ),
        (
            'SCAR-20 | Fragments (Field-Tested)', 600, 0.0, 0.2, 10, 'good-floats',
        ),
        (
            'SG 553 | Cyberforce (Field-Tested)', 700, 0.0, 0.2, 10, 'good-floats',
        ),
        (
            'MP9 | Featherweight (Field-Tested)', 650, 0.0, 0.2, 10, 'good-floats',
        ),
        (
            'MAG-7 | Insomnia (Field-Tested)', 600, 0.0, 0.2, 10, 'good-floats',
        ),
        (
            'Tec-9 | Rebel (Field-Tested)', 600, 0.0, 0.2, 10, 'good-floats',
        ),
        (
            'MP5-SD | Liquidation (Field-Tested)', 650, 0.0, 0.2, 10, 'good-floats',
        ),        
        (
            'SG 553 | Damascus Steel (Field-Tested)', 6000, 0.0, 0.2, 10, 'good-floats',
        ),
        (
            'PP-Bizon | Brass (Field-Tested)', 6000, 0.0, 0.2, 10, 'good-floats',
        ),
        (
            'M4A1-S | VariCamo (Field-Tested)', 6000, 0.0, 0.2, 10, 'good-floats',
        ),
    ]

    threads = []
    for index, item in enumerate(items):
        thread = Thread(target=seach_for_float, args=item)
        thread.start()
        threads.append(thread)
