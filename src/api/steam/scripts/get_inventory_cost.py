from ..steam_api import SteamApi
from ..enums.enums import AppIds
import argparse
import traceback
import time


def get_inventory_cost(app_id: AppIds):
    steam = SteamApi()
    inventory = steam.get_user_inventory(app_id.value, 2)
    total_cost = 0
    for hash_name, entry in inventory.items():
        if hash_name == 'app_id' or hash_name == 'context_id':
            continue
        try:
            price_overview = steam.get_price_overview(app_id.value, hash_name)
        except Exception:
            print(f'did not manage to get current price of {hash_name}')
            traceback.print_exc()
            continue

        price = price_overview.get('lowest_price')
        # sometimes there is no lowest_price key in the response
        if price is None:
            price = price_overview.get('median_price')
            print(f'[{hash_name}] no lowest_price key')
        if price is None:
            print(f'[{hash_name}] no median_price key also, skipping this item')
            continue
        
        # format: 12,33 руб, transform it to 1233 as int
        price = int(float(price.split()[0].replace(',', '.')) * 100)
        # price at which i can put a sell order
        sell_price = price - 1
        # reduce fees from it
        sell_price = SteamApi.get_price_with_fee(sell_price)

        total_item_cost = sell_price * entry['amount']
        print(f'[{hash_name}] total cost of item: {total_item_cost}')
        total_cost += total_item_cost

        time.sleep(5)

    return total_cost

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('app_id', 
                        help='id of the app whoose inventory cost should be calculated', 
                        nargs='?')
    args = parser.parse_args()
    if args.app_id is None:
        raise Exception('app_id parameter is mandatory')
    app_id = int(args.app_id)
    app_id = AppIds(app_id)

    cost = get_inventory_cost(app_id)
    print(f'cost of the inventory: {cost}')

