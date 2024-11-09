from datetime import datetime, timedelta
from ..manncostore import Manncostore
from ...steam.steam_api import SteamApi
from ...steam.enums import AppIds, Currency
import time


# if balance is leen than min balance
# stop buying
MIN_BALANCE = 100
PAUSE_SECONDS = 300


def buy_profit_items(app_id: AppIds, min_roi: float, usd_to_rub_rate: float, min_item_price: float = 10,
                     min_sales_count_per_month: int = 30):
    """
    Min item price is price in cents
    """
    steam = SteamApi()
    mannco = Manncostore()

    balance = mannco.get_balance()
    while balance > MIN_BALANCE:
        steam_prices = steam.get_price_table(app_id.value)
        mannco_prices = mannco.get_price_table(app_id)

        mannco_inventory = mannco.get_site_inventory()
        
        good_roi_items = []

        for hash_name, mannco_price in mannco_prices.items():
            if hash_name in steam_prices:
                steam_price = SteamApi.get_seller_receive_price(steam_prices[hash_name])
                mannco_price *= usd_to_rub_rate
                roi = (steam_price - mannco_price) / mannco_price * 100
                if roi >= min_roi:
                    good_roi_items.append(hash_name)

        print(f'count of potentially good items: {len(good_roi_items)}')
        for hash_name in good_roi_items:
            steam_sale_info = steam.get_sale_info(app_id.value, hash_name)
            steam_last_month_avg_price = steam_sale_info['last_month_avg_price']
            steam_last_month_avg_price = SteamApi.get_seller_receive_price(steam_last_month_avg_price)
            steam_last_month_sales_count = steam_sale_info['last_month_sales_count']
            steam_last_month_daily_sale_rate = int(steam_last_month_sales_count / 30)

            mannco_price = mannco_prices[hash_name]
            if mannco_price < min_item_price:
                print(f'bad item "{hash_name}": price = {mannco_price}')
                continue
            mannco_price *= usd_to_rub_rate

            roi = (steam_last_month_avg_price - mannco_price) / mannco_price * 100

            already_bought_count = len(mannco_inventory.get(hash_name, []))

            if roi >= min_roi and steam_last_month_sales_count >= min_sales_count_per_month:
                item_ids = []
                listings = mannco.get_item_listings(app_id.value, hash_name)
                for listing in listings:
                    listing_price = listing['price'] * usd_to_rub_rate
                    item_id = listing['id']
                    roi = (steam_last_month_avg_price - listing_price) / listing_price * 100
                    if roi >= min_roi:
                        if len(item_ids) + already_bought_count >= steam_last_month_daily_sale_rate:
                            break
                        item_ids.append(item_id)
                    else:
                        break

                if len(item_ids) != 0:
                    print(f'buying "{hash_name}" {len(item_ids)}x')
                    mannco.buy_items(item_ids)
            else:
                print(f'bad item {hash_name}: roi = {roi}, last month sale count = {steam_last_month_sales_count}')

        print(f'Sleeping for {PAUSE_SECONDS}')
        time.sleep(PAUSE_SECONDS)
        balance = mannco.get_balance()

def relist_steam_sell_orders(app_id: AppIds, min_roi: float, usd_to_rub_rate: float,
                             set_minimum_allowed_price: bool = False):
    """
    Helper function to relist items bought from manncostore ensuring that a roi is higher than `min_roi`
    """

    steam = SteamApi()
    manncostore = Manncostore()

    # getting buy prices from mannco
    now = datetime.now()
    start_date = now - timedelta(days=7)

    mannco_buy_prices = manncostore.get_buy_prices(start_date, now)
    
    def initialize_listings():
        inventory = steam.get_user_inventory(app_id.value, 2)
        listings = {}
        steam_sell_listings = steam.get_my_sell_listings()
        for sell_listing in steam_sell_listings:
            hash_name = sell_listing['hash_name']
            id_ = sell_listing['id']
            price = sell_listing['price']

            if hash_name in mannco_buy_prices:
                if hash_name in listings:
                    listings[hash_name]['item_ids_on_sell'].append({'id': id_, 'price': price})
                else:
                    listings[hash_name] = {}
                    listings[hash_name]['item_ids_to_sell'] = []
                    listings[hash_name]['item_ids_on_sell'] = [{'id': id_, 'price': price}]

        for hash_name in inventory:
            if hash_name in mannco_buy_prices:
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
            price_overview = steam.get_price_overview(app_id.value, hash_name)
            if not price_overview.get('lowest_price'):
                print(f'No lowest price for "{hash_name}"')
                continue
            lowest_price = int(float(price_overview['lowest_price'].split(' ')[0].replace(',', '.')) * 100)

            # while True:
            #     search_results = steam.search(hash_name, 0, 100, app_id.value, Currency.RUB.value)
            #     if len(search_results['results']) == 0:
            #         time.sleep(5)
            #     else:
            #         break
            # lowest_price = search_results['results'][0]['sell_price']

            buy_price = mannco_buy_prices[hash_name] * usd_to_rub_rate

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

if __name__ == "__main__":
    # buy_profit_items(AppIds.TF2, 24, 90)
    relist_steam_sell_orders(AppIds.TF2, 20, 90, True)
