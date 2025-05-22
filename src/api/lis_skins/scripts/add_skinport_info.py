from typing import Callable
from ...steam.enums import AppIds
from ...skinport.skinport import Skinport
from ..lis_skins import Lis_Skins
from ....utils import save_json, open_json
import time


def add_skinport_info(app_id: AppIds):
    items_info = open_json(f'api/lis_skins/info/formatted_api_{app_id.name.lower()}_unlocked.json')
    skinport = Skinport()

    sale_histories_dict = {}
    hash_names = list(items_info.keys())
    for i in range(0, 2001, 96):
        start_index = i
        end_index = i + 96
        hash_names_part = hash_names[start_index:end_index]
        if len(hash_names_part) == 0:
            break

        sale_histories_list = skinport.get_sale_history(app_id.value, hash_names_part, 'USD')
        for history in sale_histories_list:
            hash_name = history['market_hash_name']

            # there might be several version of the same item (most often it happens with knifes and their rare patterns)
            # these versions might cost a lot more, resulting in a wrong roi
            # example: \u2605 Bayonet | Marble Fade (Factory New)
            version = history['version']
            if version == None:
                sale_histories_dict[hash_name] = history

        print(f'hash_names[{start_index}:{end_index}]')
        time.sleep(60)

    for hash_name, history in sale_histories_dict.items():
        last_30_days_info = history['last_30_days']
        volume = last_30_days_info['volume']
        median_price = last_30_days_info['median']


        item_info = items_info[hash_name]
        item_info['skinport_avg_price'] = median_price
        item_info['skinport_volume'] = volume

        if median_price is not None:
            median_price_with_fees = Skinport.get_price_with_fees(median_price * 100)
            for listing in item_info['item_listings']:
                price = listing['price'] * 100
                roi = (median_price_with_fees - price) / price * 100
                listing['roi'] = roi

        print(f'added info about {hash_name}')
    print(f'saved skinport data to api/lis_skins/info/skinport_api_{app_id.name.lower()}_unlocked.json')
    save_json(items_info, f'api/lis_skins/info/skinport_api_{app_id.name.lower()}_unlocked.json')


def filter_item_info(conditions: Callable, app_id: AppIds):
    items_info = open_json(f'api/lis_skins/info/skinport_api_{app_id.name.lower()}_unlocked.json')
    items_info = {
            k: v for k, v in items_info.items() if conditions(v)
    }
    print(f'saved filtered data to api/lis_skins/info/filtered_skinport_api_{app_id.name.lower()}_unlocked.json')
    save_json(items_info, f'api/lis_skins/info/filtered_skinport_api_{app_id.name.lower()}_unlocked.json')

def total_possible_buy_price(app_id: AppIds, min_roi: float):
    total_buy_price = 0
    items_info = open_json(f'api/lis_skins/info/filtered_skinport_api_{app_id.name.lower()}_unlocked.json')
    for hash_name, info in items_info.items():
        curr_buy_price = 0
        buy_count = max(1, int(info['skinport_volume'] / 10))
        curr_buy_count = 0

        str_prices = []
        for listing in info['item_listings']:
            if listing['roi'] < min_roi:
                continue
            curr_buy_price += listing['price']
            curr_buy_count += 1
            str_prices.append(f'{listing["price"]}$')
            if curr_buy_count >= buy_count:
                break
        print(f'[{hash_name}] total buy price = {curr_buy_price}$, buy prices: {", ".join(str_prices)}')
        total_buy_price += curr_buy_price
    print(f'total possible buy price: {total_buy_price}$')


if __name__ == '__main__':
    min_roi = 30
    is_min_roi = lambda listings: len(listings) > 0 and listings[0].get('roi') is not None and listings[0]['roi'] >= min_roi
    conditions = lambda item: is_min_roi(item['item_listings'])

    add_skinport_info(AppIds.CSGO)
    filter_item_info(conditions, AppIds.CSGO)
    total_possible_buy_price(AppIds.CSGO, min_roi)
