"""
Auto selling on tm market
Functionality:
1) get item's names and min sell prices from google docs
2) put items on sale if they aren't
3) assure that items on sale are 1st in sell orders (if it's possible)
"""

import time
from threading import Thread
from ..tm_market_api import TmMarketApi
from ....googledocs.googledocs import get_sell_prices_trading


tm_market = TmMarketApi()

def clear(items_status):
    """
    Clear item ids sellable and item ids on sale
    """
    for hash_name in items_status:
        # set of platforms
        if hash_name == 'platforms':
            continue
        
        items_status[hash_name]['item_ids_sellable'].clear()
        items_status[hash_name]['item_ids_on_sale'].clear()
        items_status[hash_name]['status'] = 1

def refresh(items_status):
    """
    Refresh item ids sellable and item ids on sale
    """
    clear(items_status)
    
    sellable_items = []
    items_on_sale = []
    for platform in items_status['platforms']:
        # when no such items, the list is empty
        inventory_items = tm_market.get_sellable_items(platform)['items']
        sellable_items.extend(inventory_items)

        # when no such items, the site returns null
        sale_items = tm_market.get_items_on_sale(platform)['items']
        if sale_items is not None:
            items_on_sale.extend(sale_items)

    for item in sellable_items:
        hash_name = item['market_hash_name']
        if hash_name in items_status.keys():
            items_status[hash_name]['item_ids_sellable'].append(item['id'])
            items_status[hash_name]['status'] = 2
        else:
            print(f'{hash_name}: not in google docs')

    for item in items_on_sale:
        hash_name = item['market_hash_name']
        if hash_name in items_status.keys():
            items_status[hash_name]['item_ids_on_sale'].append(item['item_id'])
            items_status[hash_name]['curr_price'] = int(item['price'] * 100)
            items_status[hash_name]['status'] = 3

def check(items_status):
    """
    TODO: MAKE IT WORK FOR MULTIPLE GAMES AT ONCE
    
    1) If item is not yet on sale, start selling
    2) If item is on sale, set items to lowest price (but greater than the price in google docs)
    """
    for hash_name in items_status:
        # set of platforms
        if hash_name == 'platforms':
            continue
        
        # not sellable
        if items_status[hash_name]['status'] == 1:
            print(f'Cant start selling {hash_name}: trade ban')
            continue
        
        platform = items_status[hash_name]['platform']
        sell_orders = tm_market.get_item_sell_orders(platform, hash_name)
        lowest_price = sell_orders[0]['price']
        min_sell_price = items_status[hash_name]['min_sell_price']

        # sellable, not on sale
        if items_status[hash_name]['status'] == 2:
            if lowest_price - 1 >= min_sell_price:
                # put only 5 items on sale
                for item_id in items_status[hash_name]['item_ids_sellable'][:5]:
                    tm_market.sell_item(platform, item_id, lowest_price-1, 'RUB')
                    time.sleep(1)
                print(f'Started selling {hash_name} (5x): price = {lowest_price-1}')
            else:
                print(f'Cant start selling {hash_name}: lowest price = {lowest_price}, min sell price = {min_sell_price}')
        # sellable, on sale                
        elif items_status[hash_name]['status'] == 3:
            if lowest_price < items_status[hash_name]['curr_price']:
                if lowest_price - 1 >= min_sell_price:
                    for item_id in items_status[hash_name]['item_ids_on_sale']:
                        tm_market.set_price(platform, item_id, lowest_price-1, 'RUB')
                        time.sleep(1)
                    print(f'Relisted {hash_name}: curr price = {lowest_price-1}')
                else:
                    print(f'Do nothing with {hash_name}: lowest price = {lowest_price}, min sell price = {min_sell_price}')
            else:
                print(f'Do nothing with {hash_name}: its good')

def initialize():
    """
    Get items from google docs with min sell price
    """
    
    sell_prices = get_sell_prices_trading()
    items_status = {'platforms': set(),}
    for hash_name in sell_prices:
        items_status[hash_name] = {
            'min_sell_price': sell_prices[hash_name]['price'],
            'platform': sell_prices[hash_name]['platform'],
            'item_ids_sellable': [],
            'item_ids_on_sale': [],
            'curr_price': 0,
            'status': 1
        }
        items_status['platforms'].add(sell_prices[hash_name]['platform'])
    return items_status

def auto_selling():
    while True:
        items_status = initialize()
        refresh(items_status)
        check(items_status)
        
        time.sleep(10 * 60)

def ping():
    while True:
        # this ping works on all platforms
        r = tm_market.ping('csgo')
        print(r)
        
        time.sleep(3 * 60)

if __name__ == "__main__":
    t1 = Thread(target=auto_selling)
    t2 = Thread(target=ping)
    
    t1.start()
    t2.start()