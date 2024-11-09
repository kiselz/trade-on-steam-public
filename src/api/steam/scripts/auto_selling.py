from ..enums import AppIds, Currency
from ..steam_api import SteamApi
from datetime import datetime
import time


def relist_steam_sell_orders(app_id: AppIds, min_roi: float, buy_prices: dict[str, float]):
    """
    Helper function to relist items bought from the 3rd party site ensuring that a roi is higher than `min_roi`
    """

    steam = SteamApi()

    def initialize_listings():
        inventory = steam.get_user_inventory(app_id.value, 2, filter_options={'marketable': True})
        listings = {}
        steam_sell_listings = steam.get_my_sell_listings()
        for sell_listing in steam_sell_listings:
            hash_name = sell_listing['hash_name']
            id_ = sell_listing['id']
            price = sell_listing['price']

            if hash_name in buy_prices:
                if hash_name in listings:
                    listings[hash_name]['item_ids_on_sell'].append({'id': id_, 'price': price})
                else:
                    listings[hash_name] = {}
                    listings[hash_name]['item_ids_to_sell'] = []
                    listings[hash_name]['item_ids_on_sell'] = [{'id': id_, 'price': price}]

        for hash_name in inventory:
            if hash_name in buy_prices:
                if hash_name in listings:
                    listings[hash_name]['item_ids_to_sell'].extend(inventory[hash_name]['ids'])
                else:
                    listings[hash_name] = {
                        'item_ids_to_sell': inventory[hash_name]['ids'],
                        'item_ids_on_sell': [],
                    }
        return listings

    listings = initialize_listings()

    while True:    
        hash_names_to_delete = []
        for hash_name, listing in listings.items():
            # price_overview = steam.get_price_overview(app_id.value, hash_name)
            # if not price_overview.get('lowest_price'):
            #     print(f'No lowest price for "{hash_name}"')
            #     continue
            # lowest_price = int(float(price_overview['lowest_price'].split(' ')[0].replace(',', '.')) * 100)

            while True:
                search_results = steam.search(hash_name, 0, 100, app_id.value, Currency.RUB.value)
                if len(search_results['results']) == 0:
                    time.sleep(5)
                else:
                    break
            lowest_price = search_results['results'][0]['sell_price']

            buy_price = buy_prices[hash_name]

            my_sell_price = lowest_price - 1
            my_sell_price_with_fees = SteamApi.get_seller_receive_price(my_sell_price)
            roi = (my_sell_price_with_fees - buy_price) / buy_price * 100

            if len(listing['item_ids_to_sell']) != 0 and len(listing['item_ids_on_sell']) == 0:
                # this item should be listed and not yet on the sale
                if roi >= min_roi:
                    ids_to_sell = listings[hash_name]['item_ids_to_sell'][:5]
                    for id_ in ids_to_sell:
                        steam.sell_item(app_id.value, 2, id_, 1, my_sell_price_with_fees)
                    print(f'started selling "{hash_name}" {len(ids_to_sell)}x: setted price = {my_sell_price}')
                else:
                    print(f'Cant start selling "{hash_name}": current roi = {roi:.2f}, min roi = {min_roi}')
            elif len(listing['item_ids_on_sell']) != 0:
                # this item is already on sale

                sell_order_info = listings[hash_name]['item_ids_on_sell'][0]
                price = sell_order_info['price']
                ids_on_sell = list(map(lambda entry: entry['id'], listings[hash_name]['item_ids_on_sell']))

                if price <= lowest_price:
                    print(f'No need to relist "{hash_name}": its good')
                else:
                    if roi >= min_roi:
                        # relist items
                        for id_ in ids_on_sell:
                            steam.remove_listing(id_)
                        print(f'Will list item "{hash_name}" {len(ids_on_sell)}x: new sell price = {my_sell_price} in the next iteration')
                    else:
                        # just remove items
                        for id_ in ids_on_sell:
                            steam.remove_listing(id_)
                        print(f'Removed from sale "{hash_name}", current roi = {roi:.2f}, min roi = {min_roi}')
            else:
                # this item was fully sold
                pass
        
        count_of_item_ids_to_sell = 0
        for hash_name, listing in listings.items():
            count_of_item_ids_to_sell += len(listing['item_ids_to_sell']) + len(listing['item_ids_on_sell'])

        if count_of_item_ids_to_sell == 0:
            break

        print('Sleeping for 10 minutes')
        time.sleep(10 * 60)
        listings = initialize_listings()
