"""
Calculate how worthy all inventory items are on tm market 
"""
from ..steam_api import SteamApi
from ..enums import AppIds
from ...tm_market.tm_market_api import TmMarketApi
from ....googledocs.googledocs import get_trading_items

def get_tm_market_cost():
    steam = SteamApi()
    tm = TmMarketApi()
    tm_price_table = tm.get_item_prices(AppIds.CSGO.name.lower(), 'rub', True)

    trading_items = get_trading_items()
    cost = 0
    
    inventory = steam.get_user_inventory(AppIds.CSGO.value, 2)
    del inventory['app_id']
    del inventory['context_id']

    for hash_name in inventory:
        item_info = inventory[hash_name]
        amount = item_info['amount']

        tm_price = tm_price_table.get(hash_name, 0)
        tm_price = tm.get_price_with_fee(tm_price) / 100
        overall_curr_item_cost = (tm_price * amount)
        if hash_name in trading_items:
            buy_price = trading_items[hash_name]['buy_price'] / 100
            roi = (tm_price - buy_price) / buy_price * 100
        else:
            buy_price = 0
            roi = 0

        print(f'[{hash_name}] current tm price = {tm_price:.2f}₽, buy price = {buy_price:.2f}₽, roi = {roi:.2f}')
        cost += overall_curr_item_cost
    print(f'overall cost: {cost:.2f}₽')


if __name__ == '__main__':
    get_tm_market_cost()
