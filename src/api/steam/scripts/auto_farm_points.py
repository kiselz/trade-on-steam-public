import traceback
from ..steam_api import SteamApi
from ..enums import AppIds, Currency
from ....googledocs.googledocs import get_in_game_items
import math
import time


# dota2, tf2
APP_IDS_FOR_FARMING = [570, 440]

# how many points are received for every ruble
POINTS_PER_RUBLE = 1.03

EARNED_POINTS = 0


def prepare_in_game_items_list() -> list:
    """
    Retrieve in-game items from googledocs, remove rarely selling items,
    filter by the potential sale volume
    """
    def add_app_id_key(item: dict, app_id: int):
        item['app_id'] = app_id
        return item

    in_game_items = []
    for app_id in APP_IDS_FOR_FARMING:
        app_in_game_items = get_in_game_items(f'{app_id} in-game items')
        app_in_game_items = list(map(lambda item: add_app_id_key(item, app_id), app_in_game_items))
        in_game_items.extend(app_in_game_items)

    # filter items
    in_game_items = list(filter(
        lambda item: item['steam_roi'] >= 70 and \
                     item['steam_monthly_sale_volume'] >= 30,
        in_game_items
    ))

    # sort by potential sale volume
    in_game_items.sort(
            key=lambda item: item['steam_monthly_sale_volume'] * item['price'], 
            reverse=True
    )
    return in_game_items

def auto_farm_points():
    global EARNED_POINTS, POINTS_PER_RUBLE

    steam = SteamApi()
    balance = steam.get_balance()
    
    in_game_items = prepare_in_game_items_list()

    # hash_name -> in game price
    bought_items = {}
    while True:
        print(f'Earned points: {EARNED_POINTS}')

        sell_listings = steam.get_my_sell_listings()
        listed_hash_names = list(map(lambda listing: listing['hash_name'], sell_listings))

        # determine which items were sold
        for hash_name in bought_items:
            if hash_name not in listed_hash_names:
                price = bought_items[hash_name]
                EARNED_POINTS += price * POINTS_PER_RUBLE
        
        # 1st step: buy items
        for item in in_game_items:
            price = item['price']
            monthly_sale_volume = item['steam_monthly_sale_volume']
            app_id = item['app_id']
            item_id = item['item_id']
            hash_name = item['hash_name']
            daily_sell_rate = monthly_sale_volume / 30

            if hash_name in listed_hash_names:
                print(f'not buying {hash_name}: already listed')
                continue

            buy_count = min(int(daily_sell_rate), int(balance / price))
            if buy_count == 0:
                print(f'not buying {hash_name}: not enough balance to buy')
                continue

            item_nameid = steam.get_item_nameid(app_id, hash_name)
            orders_histogram = steam.get_item_orders_histogram('RU', 'english', Currency.RUB, item_nameid, AppIds(app_id), hash_name)
            lowest_price = int(orders_histogram['lowest_sell_order'])
            my_price = math.ceil(price / 0.87)

            if lowest_price <= my_price:
                print(f'not buying {hash_name}: my sell price = {my_price}, current lowest price = {lowest_price}')
                continue

            steam.buy_in_game_item(AppIds(app_id), item_id, buy_count, price)
            print(f'buying {hash_name}: {price} {buy_count}x')
            bought_items[hash_name] = price

        # 2nd step: list bought items
        for app_id in APP_IDS_FOR_FARMING:
            inventory = steam.get_user_inventory(app_id, 2)

            for hash_name, inv_info in inventory.items():
                if hash_name not in bought_items: 
                    continue
                
                my_price = math.ceil(bought_items[hash_name] / 0.87)
                for asset_id in inv_info['ids']:
                    steam.sell_item(app_id, 2, asset_id, 1, bought_items[hash_name])

                print(f'put on sale {hash_name} for {my_price}')

        print(f'sleeping for 10 minutes')
        time.sleep(10 * 60)


if __name__ == "__main__":
    try:
        auto_farm_points()
    except (Exception, KeyboardInterrupt) as e:
        traceback.print_exc()
        print(f'Earned points: {EARNED_POINTS}')

