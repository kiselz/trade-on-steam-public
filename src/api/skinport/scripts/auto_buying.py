from ...skinport.skinport import Skinport
from ...steam.steam_api import SteamApi
from ...steam.enums import AppIds, Currency
import time


def buy_profit_items(app_id: AppIds, min_roi: float, eur_to_rub_rate: float,
                     balance_threshold: int = -1,
                     min_item_price: int = -1,
                     min_last_month_sales_count = 300,
                     lock: int = 0):
    """
    Buy profit items to sell on steam

    balance_threshold should be in eurocents
    min_item_price should be in eurocents
    lock - int value between 0 and 8
    """
    skinport = Skinport()
    steam = SteamApi()

    steam_price_table = steam.get_price_table(app_id.value)
    
    balance = skinport.get_balance()
    # balance = 10000
    balance *= eur_to_rub_rate
    total_spent_balance = 0

    bought_hash_names = set()
    sell_listings = steam.get_my_sell_listings()
    for listing in sell_listings:
        bought_hash_names.add(listing['hash_name'])

    inventory = steam.get_user_inventory(app_id.value, 2)
    for hash_name in inventory:
        bought_hash_names.add(hash_name)

    try_count = 0

    while balance >= balance_threshold * eur_to_rub_rate:
        print(f'Current balance: {balance}')

        if try_count % 10 == 0 and try_count != 0:
            steam_price_table = steam.get_price_table(app_id.value)

        skinport_price_table = skinport.get_price_table(app_id, Currency.EUR)
        # filter items to buy items with the price that is greater or equal to the given min_item_price
        skinport_price_table = {hash_name: price for hash_name, price in skinport_price_table.items()
                                if price >= min_item_price}
        for hash_name in skinport_price_table:
            skinport_price_table[hash_name] *= eur_to_rub_rate

        roi_table = {}
        for hash_name, skinport_price in skinport_price_table.items():
            if hash_name not in steam_price_table:
                continue

            steam_price = steam_price_table[hash_name]
            steam_price = SteamApi.get_seller_receive_price(steam_price)
            roi = (steam_price - skinport_price) / skinport_price * 100
            roi_table[hash_name] = roi

        # items that cost less than a current balance and roi of these items is more than min roi
        roi_table = {key: roi_table[key] for key in roi_table 
                     if roi_table[key] >= min_roi and skinport_price_table[key] <= balance}

        print(f'Count of potentially good items: {len(roi_table)}')

        for hash_name, roi in roi_table.items():
            # if balance < balance_threshold:
            #     break

            if hash_name in bought_hash_names:
                continue

            steam_sale_info = steam.get_sale_info(app_id.value, hash_name)
            last_month_avg_price = SteamApi.get_seller_receive_price(steam_sale_info['last_month_avg_price'])
            last_month_sale_count = steam_sale_info['last_month_sales_count']
            skinport_price = skinport_price_table[hash_name]
            last_month_roi = (last_month_avg_price - skinport_price) / skinport_price * 100
            steam_price = steam_price_table[hash_name]
            steam_price = SteamApi.get_seller_receive_price(steam_price)

            buy_count = int(last_month_sale_count / 30)

            if last_month_roi >= min_roi and last_month_sale_count >= min_last_month_sales_count:
                max_buy_price = int(last_month_avg_price / (min_roi / 100 + 1) / eur_to_rub_rate)
                print(f'bought {hash_name} {buy_count}x, max buy price: {max_buy_price}')

                item_listings = skinport.get_item_listings(app_id, hash_name, lock)
                item_listings = list(filter(lambda item: item['price'] <= max_buy_price, item_listings))
                buy_count = min(buy_count, len(item_listings))

                if buy_count == 0:
                    continue

                for listing in item_listings:
                    skinport.buy_item(listing['sale_id'], listing['price'])
                    total_spent_balance += listing['price']
                    balance -= listing['price']
                    time.sleep(3)

                # print(f'total spent balance: {total_spent_balance}')
                print(f'bought {hash_name} {buy_count}x')
        break

if __name__ == '__main__':
    buy_profit_items(AppIds.CSGO, 30, 110, 200, 40)
