from ..tm_market_api import TmMarketApi
from ...steam.steam_api import SteamApi
from ...steam.enums import AppIds, Currency
from datetime import datetime
from src.trading_schemes.trading_schemes import buy_list_steam_to_tm
import time



def spam_sale_history(hash_name: str, sales_count: int, buyer_account: str, seller_account: str):
    """
    Do the same shit as with this item: https://market.csgo.com/en/?search=Sticker%20%7C%20sdy%20%7C%20Rio%202022
    """
    buyer_tm = TmMarketApi(buyer_account)
    seller_tm = TmMarketApi(seller_account)

    game = AppIds.CSGO.name.lower()

    seller_inventory = seller_tm.get_sellable_items(game)
    seller_items = seller_inventory['items']
    seller_items = list(filter(lambda item: item['market_hash_name'] == hash_name, seller_items))
    item_ids = list(map(lambda item: item['id'], seller_items))

    current_sales_count = 0
    while current_sales_count < sales_count:
        if len(item_ids) == 0:
            print(f'No more item for selling left!')
            break
        item_id_to_sell = item_ids.pop(0)
        sell_price = 0
        seller_tm.sell_item(game, item_id_to_sell, sell_price, Currency.RUB.name)

        listings = buyer_tm.get_item_listings(AppIds.CSGO.value, hash_name, False)['data'][hash_name]
        buyer_listings = list(filter(lambda listing: int(listing['price']) == sell_price, listings))
        buyer_listing = buyer_listings[0]
        now = datetime.now()
        # price shuold match with the price in the order
        # otherwise the item will be not bought
        buyer_tm.buy_item(AppIds.CSGO, hash_name, sell_price, buyer_listing['id'])
        print(f'{now}: bought an item {hash_name} for {sell_price}')

        current_sales_count += 1
        print('waiting 1 hour')
        time.sleep(60 * 60)


def find_good_items_for_spamming():
    filter_item_func = lambda item: item['buy_place_price'] >= 200 and \
                                    item['sell_place_daily_sale_rate'] >= 0 and \
                                    item['sell_place_daily_sale_rate'] <= 2 and \
                                    item['buy_place_last_month_sales_count'] >= 1500
    buy_list_steam_to_tm(AppIds.CSGO, filter_item_func, True)


if __name__ == '__main__':
    find_good_items_for_spamming()
    # spam_sale_history()
