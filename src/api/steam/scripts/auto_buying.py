from .check_inventory_limit import check_inventory_limit
from ...tm_market.tm_market_api import TmMarketApi
from ..steam_api import SteamApi
from ..enums.enums import Currency, AppIds
from ...tm_market.tm_market_api import TmMarketApi
from ....utils import open_json, save_json
from ....googledocs.googledocs import update_trading_item, get_in_game_items
from ....db.db import Database
from datetime import datetime
import math
import random
import time


# items that have constantly nearly positive roi when selling on tm market
ALWAYS_GOOD_ITEMS = open_json('api/steam/info/always_good_items_for_buying.json')

USD_TO_RUB_RATE = 80

def buy_always_good_items(check_inventory_before_buying: bool = True):
    """
    Buy items that always have positive roi 
    The list of such items is located at 'api/steam/info/always_good_items_for_buying.json'
    To find new such items, use method 'find_items_with_positive_roi' from steam.scripts.find_good_items
    """
    global ALWAYS_GOOD_ITEMS

    steam = SteamApi('chatthong')
    inventory = steam.get_user_inventory(730, 2)
    inv_hash_names = list(inventory.keys())
    tm_market = TmMarketApi()

    # dont buy items that are already in the inventory
    if check_inventory_before_buying:
        ALWAYS_GOOD_ITEMS = list(filter(lambda hash_name: hash_name not in inv_hash_names, ALWAYS_GOOD_ITEMS))

    for item in ALWAYS_GOOD_ITEMS:
        hash_name = item['hash_name']
        app_id = item['app_id']

        steam_url = SteamApi.get_market_url(app_id, hash_name)
        tm_url = TmMarketApi.get_market_url(app_id, hash_name)


        tm_market_sell_history = tm_market.get_item_sales(app_id, hash_name)
        last_week_sell_history = tm_market.filter_history(tm_market_sell_history, 'week')
        if len(last_week_sell_history) == 0:
            continue

        daily_sale_rate = max(2, math.trunc(tm_market.get_sales_per_day(last_week_sell_history)))
        # convert it to rubles and then to kopekcs (1/100th of a ruble)
        last_week_avg_price = tm_market.get_avg_price(last_week_sell_history) * USD_TO_RUB_RATE * 100
        last_week_avg_price_with_fees = tm_market.get_price_with_fee(last_week_avg_price)
        #steam_listings = steam.search_item_listings(hash_name, '', 0, 100, 'RU', 5)

        # creating a buy order
        item_nameid = steam.get_item_nameid(app_id, hash_name)
        orders_histogram = steam.get_item_orders_histogram('RU', 'english', Currency.RUB, item_nameid, AppIds(app_id).CSGO, hash_name)
        highest_buy_order = int(orders_histogram['highest_buy_order'])
        my_buy_order_price = highest_buy_order + 1
        if last_week_avg_price >= my_buy_order_price:
            steam.create_buy_order(AppIds(app_id), hash_name, Currency.RUB, my_buy_order_price, daily_sale_rate)
            table_price = math.ceil(my_buy_order_price // USD_TO_RUB_RATE)
            print(f'Created a buy order for {hash_name} {daily_sale_rate}x,'  
                    f'buy price: {my_buy_order_price}, expected sell price: {last_week_avg_price:.2f}')
            update_trading_item(hash_name, AppIds(app_id), f'{table_price}', steam_url, f'{table_price}', tm_url,
                                'steam-tm_market')
        
        # buying from listings
        """
        steam_listings_arr = list(steam_listings['listinginfo'].values())
        steam_listings_arr = list(
            filter(
                lambda listing: listing['converted_price_per_unit'] + listing['converted_fee_per_unit'] <= last_week_avg_price, 
                steam_listings_arr
            )
        )

        if len(steam_listings_arr) == 0:
            print(f'{hash_name}: no listings with price less than last week avg price')
            continue
        
        steam_listings_arr = steam_listings_arr[:daily_sale_rate]

        total_price = 0
        for listing in steam_listings_arr:
            price_without_fee = listing['converted_price_per_unit']
            fee = listing['converted_fee_per_unit']
            total_price += price_without_fee + fee
            steam.buy_item(730, hash_name, listing['listingid'], price_without_fee, fee, 5)

        if len(steam_listings_arr) != 0:
            avg_buy_price = total_price / len(steam_listings_arr)
            print(f'Bought {hash_name} {len(steam_listings_arr)}x, avg buy price: {avg_buy_price:.2f}, expected sell price: {last_week_avg_price:.2f}')
            update_trading_item(hash_name, f'{avg_buy_price/100:.2f}', f'{avg_buy_price/100:.2f}')
        """

def buy_good_items(check_inventory_before_buying: bool = True):
    """
    Buy items obtained through 'find_good_items' function from steam.scripts.find_good_items module
    """
    falling_items = open_json('api/steam/info/falling_items.json')

    steam = SteamApi('chatthong')
    inventory = steam.get_user_inventory(730, 2)
    inv_hash_names = list(inventory.keys())

    db = Database()

    # remove items that are already in the inventory
    if check_inventory_before_buying:
        falling_items = list(filter(lambda item: item['market_hash_name'] not in inv_hash_names, falling_items))
    
    # remove items that I have buy orders for
    buy_orders = steam.get_my_buy_orders()
    buy_orders_hash_names = [order['hash_name'] for order in buy_orders]
    falling_items = list(filter(lambda item: item['market_hash_name'] not in buy_orders_hash_names, falling_items))

    balance = steam.get_balance()
 
    # reducing the size to 10 just because
    falling_items = falling_items[:40]
    bought_items = []

    get_orders_count_until_target_price = lambda target_price, sell_orders: \
        len(list(filter(lambda order: int(order['price']) <= target_price, sell_orders)))

    for item in falling_items:
        hash_name = item['market_hash_name']
        daily_sale_rate = int(item['tm_last_month_daily_sale_rate'])
        daily_sale_rate -= item['tm_market_supply_7d'] / 7 # account for a new supply
        steam_market_last_week_avg_price = item['steam_market_last_week_avg_price']
        steam_url = SteamApi.get_market_url(AppIds.CSGO.value, hash_name)
        tm_url = TmMarketApi.get_market_url(AppIds.CSGO.value, hash_name)

        
        item_nameid = steam.get_item_nameid(AppIds.CSGO.value, hash_name)
        orders_histogram = steam.get_item_orders_histogram('RU', 'english', Currency.RUB, item_nameid, AppIds.CSGO, hash_name)
        highest_buy_order = int(orders_histogram['highest_buy_order'])
        my_buy_order_price = highest_buy_order + 1

        if steam_market_last_week_avg_price < my_buy_order_price:
            continue

        tm_sell_orders_id = db.get_tm_sell_orders(hash_name, 1)[0]
        ts = tm_sell_orders_id['ts']
        tm_sell_orders_datetime = datetime.fromtimestamp(ts)
        print(f'tm sell orders were updated last time on {tm_sell_orders_datetime}')
        tm_sell_orders = db.get_tm_sell_orders_by_ids([tm_sell_orders_id['sell_orders_ids']])

        tm_sell_target_price = my_buy_order_price
        tm_orders_count = get_orders_count_until_target_price(tm_sell_target_price, tm_sell_orders)
        days_until_target_price = math.ceil(tm_orders_count / daily_sale_rate)
        if days_until_target_price > 8:
            print(f'[{hash_name}] too much orders on tm market, skipping it')
            break

        buy_count = min(int(balance / my_buy_order_price), int(daily_sale_rate))
        if buy_count != 0:
            print(f'Set buy order for {hash_name} {buy_count}x: {my_buy_order_price}')
            bought_items.append(item)
            steam.create_buy_order(AppIds.CSGO, hash_name, Currency.RUB, my_buy_order_price, daily_sale_rate)
            update_trading_item(hash_name, AppIds.CSGO, f'{my_buy_order_price/100:.2f}', steam_url, f'{my_buy_order_price/100:.2f}', tm_url,
                                'steam-tm_market', steam.nickname)

        time.sleep(10)

    print(f'Saved all bought item information in api/steam/info/bought_items.json')
    save_json(bought_items, 'api/steam/info/bought_items.json')


def buy_always_good_ingame_items(app_id: AppIds):
    """
    Buy good ingame items
    Maybe I should include them in 'buy_good_items' function
    """

    steam = SteamApi()
    tm = TmMarketApi()

    worksheet_in_game_items = get_in_game_items(f'{app_id.value} in-game items')
    worksheet_in_game_items_dict = {
            item['hash_name']: item for item in worksheet_in_game_items
    }
    actual_in_game_items = steam.scrape_in_game_items(app_id)
    actual_in_game_items_dict = {
            item['hash_name']: item for item in actual_in_game_items
    }
    # i need kopecks, cents, not rubles or dollars
    for item, entry in actual_in_game_items_dict.items():
        entry['price'] = int(entry['price'] * 100)

    # Ensure that the information in the worksheet is up to date
    prices_changed = False
    items_disappear = False
    disappeared_hash_names = []
    for hash_name in worksheet_in_game_items_dict:
        if hash_name not in actual_in_game_items_dict:
            items_disappear = True
            disappeared_hash_names.append(hash_name)
        else:
            actual_price = actual_in_game_items_dict[hash_name]['price']
            worksheet_price = worksheet_in_game_items_dict[hash_name]['price']
            if actual_price != worksheet_price:
                prices_changed = True

    if items_disappear:
        print(f'Refresh worksheet, some items ({disappeared_hash_names}) from the worksheet are not buyable anymore')
        return
    if prices_changed:
        print(f'Refresh worksheet, the prices have changed')
        return
    
    # current_balance = steam.get_balance()
    current_balance = 1000000
    buy_urls = []
    
    # i want to buy different items, not the same ones every time
    # TODO: consider implementing it through the inventory checking
    random.shuffle(worksheet_in_game_items)

    for item in worksheet_in_game_items:
        hash_name = item['hash_name']
        item_id = item['item_id']
        in_game_price = item['price']

        # skip the item if i cant even buy it
        if int(current_balance / in_game_price) == 0:
            continue

        steam_url = SteamApi.get_market_url(app_id.value, hash_name)
        tm_url = TmMarketApi.get_market_url(app_id.value, hash_name)

        tm_market_sell_history = tm.get_item_sales(app_id.value, hash_name)
        last_week_tm_sell_history = tm.filter_history(tm_market_sell_history, 'week')
        weekly_daily_sale_rate = math.trunc(tm.get_sales_per_day(last_week_tm_sell_history, 7))
        last_week_tm_avg_price = tm.get_avg_price(last_week_tm_sell_history)
        last_week_tm_avg_price_with_fees = tm.get_price_with_fee(last_week_tm_avg_price)

        last_month_tm_sell_history = tm.filter_history(tm_market_sell_history, 'month')
        tm_monthly_daily_sale_rate = len(last_month_tm_sell_history) / 30
        last_month_tm_avg_price = tm.get_avg_price(last_month_tm_sell_history)
        last_month_tm_avg_price_with_fees = tm.get_price_with_fee(last_month_tm_avg_price)


        last_month_steam_sell_history = steam.get_last_month_sale_info(app_id.value, hash_name)
        last_month_steam_avg_price = last_month_steam_sell_history[2]
        # last_week_steam_sell_history = steam.get_last_week_sale_info(app_id.value, hash_name, None, None)
        # last_week_steam_avg_price = last_week_steam_sell_history[2]
        # steam_price_overview = steam.get_price_overview(app_id.value, hash_name)

        if last_week_tm_avg_price_with_fees >= in_game_price and tm_monthly_daily_sale_rate >= 1 and \
           last_month_steam_avg_price >= in_game_price:
            # TODO: implement function in the steam class for buying in-game items
            buy_count = min(int(current_balance / in_game_price), int(tm_monthly_daily_sale_rate))
            buy_urls.append(f'https://store.steampowered.com/buyitem/{app_id.value}/{item_id}/{buy_count}')
            current_balance -= in_game_price * buy_count
            print(f'buy this item: {hash_name}: {buy_count}x = {in_game_price * buy_count}')
            # update_trading_item(hash_name, f'{in_game_price:.2f}', steam_url, f'{in_game_price:.2f}', tm_url)
        else:
            print(f'bad item: {hash_name}, dont buy it')
    print(f'done, saved data to api/steam/info/good_in_game_items.json')
    save_json(buy_urls, 'api/steam/info/good_in_game_items.json')

if __name__ == "__main__":
    # buy_always_good_items(True)
    # check_inventory_limit(AppIds.CSGO)

    buy_good_items()

    # buy_always_good_ingame_items(AppIds.CSGO)
