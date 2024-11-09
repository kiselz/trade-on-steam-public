from ...tm_market.tm_market_api import TmMarketApi
from ..steam_api import SteamApi
from ..enums import AppIds, Currency
from src.utils import open_json, save_json
import time
import traceback


def find_buy_orders_profit(app_id: AppIds):
    """
    Find such items that one can buy with buy order and then sell at higher price
    """
    steam = SteamApi()
    steam_price_table = steam.get_price_table(app_id.value)
    tm = TmMarketApi()

    count_of_items = len(steam_price_table)
    
    items_info = []
    try:
        for index, item in enumerate(steam_price_table.items()):
            # if index % 3000 == 0 and index != 0:
            #     print('waiting 1 hour to avoid ip from blocking')
            #     time.sleep(60 * 60)

            hash_name = item[0]
            current_price = item[1]
            # get sale info
            while True:
                try:
                    steam_sale_info = steam.get_sale_info(730, hash_name)
                    break
                except Exception as e:
                    print(e)
                    traceback.print_exc()
                    print('waiting 1 hour')
                    time.sleep(60 * 60)

            item_nameid = steam_sale_info['item_nameid']
            orders_histogram = steam.get_item_orders_histogram('RU', 'english', Currency.RUB, item_nameid,
                                                                app_id, hash_name)
            if not orders_histogram.get('highest_buy_order'):
                print(f'no buy orders for {hash_name}')
                highest_buy_order = -6666666666666666666
                my_buy_order_price = highest_buy_order 
            else:
                highest_buy_order = int(orders_histogram['highest_buy_order'])
                my_buy_order_price = highest_buy_order + 1

            tm_history = tm.get_item_sales(app_id.value, hash_name)
            tm_last_month_sell_history = tm.filter_history(tm_history, 'month')
            tm_last_month_sales_count = len(tm_last_month_sell_history)
            tm_last_month_daily_sale_rate = tm_last_month_sales_count / 30
            tm_last_month_avg_price = tm.get_avg_price(tm_last_month_sell_history)
            tm_last_month_avg_price_with_fees = tm.get_price_with_fee(tm_last_month_avg_price)
            tm_roi = (tm_last_month_avg_price_with_fees - highest_buy_order) / highest_buy_order * 100

            current_price_with_fees = SteamApi.get_seller_receive_price(current_price)
            steam_roi = (current_price_with_fees - my_buy_order_price) / my_buy_order_price * 100

            steam_url = SteamApi.get_market_url(app_id.value, hash_name)
            tm_url = TmMarketApi.get_market_url(app_id.value, hash_name)

            info = {
                'hash_name': hash_name,
                'current_price': current_price_with_fees,
                'highest_buy_order': highest_buy_order,
                'tm_last_month_avg_price_with_fees': tm_last_month_avg_price_with_fees,
                'tm_roi': tm_roi,
                'steam_roi': steam_roi,
                'steam_profit': current_price_with_fees - my_buy_order_price,
                'steam_url': steam_url,
                'steam_last_day_sales_count': steam_sale_info['last_day_sales_count'],
                'steam_last_week_sales_count': steam_sale_info['last_week_sales_count'],
                'steam_last_month_sales_count': steam_sale_info['last_month_sales_count'],
                'tm_url': tm_url,
                'tm_last_month_sales_count': tm_last_month_sales_count,
            }
            items_info.append(info)
            print(f'[{index}/{count_of_items}] Added info about {hash_name}')
    except (Exception, KeyboardInterrupt) as e:
        traceback.print_exc()

    items_info.sort(key=lambda entry: entry['tm_roi'], reverse=True)
    print(f'done, saving data to api/steam/info/{app_id.value}_buy_orders_profit.json')
    save_json(items_info, f'api/steam/info/{app_id.value}_buy_orders_profit.json')


def filter_buy_orders_profit(app_id: AppIds, include_item_conditions):
    items_info = open_json(f'api/steam/info/{app_id.value}_buy_orders_profit.json')
    items_info = list(filter(include_item_conditions, items_info))
    print(f'done filtering, saving data to api/steam/info/{app_id.value}_filtered_buy_orders_profit')
    save_json(items_info, f'api/steam/info/{app_id.value}_filtered_buy_orders_profit.json')


if __name__ == "__main__":
    # find_buy_orders_profit(AppIds.CSGO)
    
    # """
    include_item_conditions = lambda item: item['highest_buy_order'] >= 1000 and \
                                           item['tm_roi'] > 0 and\
                                           item['steam_last_month_sales_count'] >= 100 and \
                                           item['tm_last_month_sales_count'] >= 20
    filter_buy_orders_profit(AppIds.CSGO, include_item_conditions)
    # """
