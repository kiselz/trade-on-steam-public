from ..tm_market_api import TmMarketApi
from ...steam.steam_api import SteamApi
from ....db.db import Database
from ....utils import *
import time


def buy_profit_items(min_price: float, max_price: float, min_roi: int, min_last_week_sales: int):
    """
    Buy profit items to sale on steam

    Params:
        `min_price (float)`: min price in rubles \n
        `max_price (float)`: max price in rubles \n
        `min_roi (int)`: min roi in percentage \n
        `min_last_week_sales (int)`: minimum amount of sales on steam last week
    """
    
    steam = SteamApi()
    tm = TmMarketApi()
    db = Database()

    r = tm.search_items_most_profit('csgo', min_price, max_price, 0)
    last_page = r['data']['items']['paginatorInfo']['lastPage']
    page_number = 0
    buy_info = []
    while page_number <= last_page:
        for data in r['data']['items']['data']:
            hash_name = data['market_hash_name']

            steam_info = db.get_steam_market_info(hash_name)
            if steam_info is None:
                print(f'[{hash_name}]: No steam info')
                continue
            
            last_week_sales, steam_avg_price, steam_url = steam_info[1], steam_info[2], steam_info[3]
            if last_week_sales < min_last_week_sales:
                print(f'[{hash_name}]: Only {last_week_sales} sales last ')
                continue

            tm_url = TmMarketApi.get_market_url('csgo', hash_name)
            
            good_sell_orders = []
            sell_orders = tm.get_item_sell_orders('csgo', hash_name)
            for sell_order in sell_orders:
                buy_price = sell_order['price']
                roi = ((steam_avg_price - buy_price) / buy_price) * 100
                if roi < min_roi:
                    break
                else:
                    good_sell_orders.append(sell_order)
            
            if len(good_sell_orders) == 0:
                print(f'[{hash_name}]: No good sell orders')
            else:
                buy_info.append({
                    'hash_name': hash_name,
                    'buy_url': tm_url,
                    'sell_url': steam_url,
                    'good_orders': good_sell_orders,
                })
                save_json(buy_info, 'api/tm_market/info/buy_info.json')
                os.system('mpg123 src/api/tm_market/scripts/coin.mp3')
                print(f'[{hash_name}]: Perfect')
        page_number += 1

if __name__ == "__main__":
    os.system('mpg123 src/api/tm_market/scripts/coin.mp3')
    buy_profit_items(50, 700, 30, 120)