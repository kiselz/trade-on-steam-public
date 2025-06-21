from ....utils import open_json, save_json
from ..tm_market_api import TmMarketApi
from datetime import datetime, timedelta
import time


def calculate_weekly_prices(tm: TmMarketApi, history: list) -> list[float]:
    week_delta = timedelta(days=7)
    start_date = datetime.fromtimestamp(history[-1]['time']) # 'lowest' timestamp
    end_date = datetime.fromtimestamp(history[0]['time']) # 'highest' timestamp
    
    weekly_prices = []

    while start_date <= end_date:
        next_week_date = start_date + week_delta
        filtered_tm_sell_history = tm.filter_history(history, 'timestamp', next_week_date.timestamp(), start_date.timestamp())

        avg_weekly_tm_price = 0
        for sale in filtered_tm_sell_history:
            avg_weekly_tm_price += int(sale['price'] * 100)
        if len(filtered_tm_sell_history) != 0:
            avg_weekly_tm_price /= len(filtered_tm_sell_history)

        weekly_prices.append(avg_weekly_tm_price)
        start_date += week_delta
    return weekly_prices
        


def find_falling_items():
    items = open_json('api/tm_market/info/low_supplies_skins.json')
    tm = TmMarketApi(create_cloud_scraper=True)

    falling_items = []
    for item in items:
        hash_name = item['Hash_name']

        history = tm.get_item_latest_sales('csgo', hash_name)

        now = datetime.now()
        now_ts = int(now.timestamp())
        end_date = now - timedelta(days=180)
        end_ts = int(end_date.timestamp())
        history = tm.filter_history(history, 'timestamp', now_ts, end_ts)
        sum_of_prices = sum(list(map(lambda entry: entry['price'] * 100, history)))
        avg_price = sum_of_prices / len(history) if len(history) != 0 else 0
        weekly_prices = calculate_weekly_prices(tm, history)

        diffs = [price - avg_price for price in weekly_prices]
        
        if len(weekly_prices) >= 8 and \
           diffs[-1] < 0 and diffs[-2] < 0 and \
           diffs[-3] < 0 and diffs[-4] < 0 and \
           diffs[-5] < 0 and diffs[-6] < 0 and \
           diffs[-7] < 0 and diffs[-8] < 0:
               print(f'this one is falling! {hash_name}')
               falling_items.append(item)
        else:
           print(f'this item is not falling! {hash_name}')

        time.sleep(1)

    print('done, saved falling skins under the path "api/tm_market/info/falling_low_supplies_skins.json"')
    save_json(falling_items, 'api/tm_market/info/falling_low_supplies_skins.json')

if __name__ == '__main__':
    find_falling_items()
