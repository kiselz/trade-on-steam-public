from collections.abc import Callable
from ..skinport import Skinport
from ...steam.steam_api import SteamApi
from ...steam.enums import AppIds, Currency
from ....utils import save_json, open_json
from ....db.db import Database
from datetime import datetime, timedelta


def find_items_for_selling(app_id: AppIds, eur_to_rub_rate: float):
    skinport = Skinport()
    steam = SteamApi()
    steam_price_table = steam.get_price_table(app_id.value)
    items_history  = skinport.get_sale_history(app_id.value, [], 'EUR')

    roi_table = []

    for item_info in items_history:
        hash_name = item_info['market_hash_name']

        last_30_days_info = item_info['last_30_days']

        if last_30_days_info['avg'] is None or last_30_days_info['median'] is None:
            continue
        # convert to rubles and kopekcs
        avg_price = last_30_days_info['avg'] * eur_to_rub_rate * 100
        avg_price_with_fees = Skinport.get_price_with_fees(avg_price)
        median_price = last_30_days_info['median'] * eur_to_rub_rate * 100
        median_price_with_fees = Skinport.get_price_with_fees(median_price)

        if hash_name not in steam_price_table:
            continue

        volume = last_30_days_info['volume']

        steam_price = steam_price_table[hash_name]
        avg_price_roi = (avg_price_with_fees - steam_price) / steam_price * 100
        median_price_roi = (median_price_with_fees - steam_price) / steam_price * 100
        roi_table.append({
            'hash_name': hash_name,
            'steam_url': SteamApi.get_market_url(app_id.value, hash_name),
            'skinport_url': Skinport.get_market_url(app_id.name.lower(), hash_name),
            'last_month_avg_price_roi': avg_price_roi,
            'last_month_median_price_roi': median_price_roi,
            'last_month_volume': volume,
            'last_month_skinport_avg_price': avg_price,
            'last_month_skinport_median_price': median_price,
            'steam_price': steam_price,
        })

    roi_table.sort(key=lambda item: item['last_month_median_price_roi'], reverse=True)
    save_json(roi_table, f'api/skinport/info/items_for_selling_{app_id.value}.json')
    print(f'done, saved data to api/skinport/info/items_for_selling_{app_id.value}.json')


def filter_items_for_selling(app_id: AppIds, filter_func: Callable):
    items_info = open_json(f'api/skinport/info/items_for_selling_{app_id.value}.json')
    items_info = list(filter(filter_func, items_info))
    save_json(items_info, f'api/skinport/info/filtered_items_for_selling_{app_id.value}.json')
    print(f'done, saved filtered data to api/skinport/info/filtered_items_for_selling_{app_id.value}.json')

def buy_items_for_selling(steam_username: str, app_id: AppIds, check_inventory: bool = True):
    items_info = open_json(f'api/skinport/info/filtered_items_for_selling_{app_id.value}.json')
    steam = SteamApi(steam_username)
    steam_balance = steam.get_balance()
    inventory = steam.get_user_inventory(730, 2)
    inv_hash_names = list(inventory.keys())

    for item_info in items_info:
        hash_name = item_info['hash_name']

        # dont buy an item that is already in the inventory
        if check_inventory and hash_name in inv_hash_names:
            continue

        item_nameid = steam.get_item_nameid(app_id.value, hash_name)
        orders_histogram = steam.get_item_orders_histogram('RU', 'english', Currency.RUB, item_nameid, AppIds(app_id).CSGO, hash_name)
        highest_buy_order = int(orders_histogram['highest_buy_order'])
        my_buy_order_price = highest_buy_order + 1

        buy_count = int(item_info['last_month_volume'] / 30)
        buy_count = min(buy_count, int(steam_balance / my_buy_order_price))
        if buy_count <= 0:
            continue

        steam.create_buy_order(app_id, hash_name, Currency.RUB, my_buy_order_price, buy_count)
        print(f'created buy order for {hash_name} {buy_count}x, buy price = {my_buy_order_price}')

if __name__ == '__main__':
    find_items_for_selling(AppIds.CSGO, 110)
    
    # TODO: do not buy items that were released rececntly (less than 6 months ago for example)
    # otherwise there is a big chance that the price for such items will decrease after i bought it
    db = Database()
    def get_item_release_duration(hash_name: str) -> timedelta:
        """How much time has passed since the release of the item"""
        sell_history = db.get_steam_sell_history(hash_name)
        if sell_history is None:
            # no history in the db, assume that item was released now
            return timedelta(days=0)
        first_sale_date = sell_history[0][0]
        first_sale_datetime = datetime.strptime(first_sale_date, '%b %d %Y %H: +0')
        return datetime.now() - first_sale_datetime

    filter_func = lambda item: item['last_month_volume'] >= 30 and \
                               item['last_month_median_price_roi'] >= 0 and \
                               item['steam_price'] >= 1000 and \
                               get_item_release_duration(item['hash_name']) >= timedelta(days=180)
    filter_items_for_selling(AppIds.CSGO, filter_func)

    buy_items_for_selling('chatthong', AppIds.CSGO)
