from src.utils import open_json, save_json
from src.api.tm_market.tm_market_api import TmMarketApi
from datetime import datetime, timedelta


tm = TmMarketApi(create_cloud_scraper=True)
hash_name = 'Five-SeveN | Retrobution (Field-Tested)'

tm_history = tm.get_item_latest_sales('csgo', hash_name)
now = datetime.now()
now_ts = int(now.timestamp())
six_months_ago_date = now - timedelta(days=180)
six_months_ago_ts = int(six_months_ago_date.timestamp())
tm_history = tm.filter_history(tm_history, 'timestamp', now_ts, six_months_ago_ts)


start_date = datetime.fromtimestamp(tm_history[0]['time'])
last_date = datetime.fromtimestamp(tm_history[-1]['time'])
avg_prices = []
while start_date >= last_date:
    end_date = start_date - timedelta(days=7)
    week_history = tm.filter_history(tm_history, 'timestamp', int(start_date.timestamp()), int(end_date.timestamp()))
    total_volume = sum(list(map(lambda sale: sale['price'], week_history)))
    total_sales_count = len(week_history)
    avg_price = total_volume / total_sales_count if total_sales_count != 0 else 0

    avg_prices.append([str(start_date), str(end_date), avg_price])

    start_date = end_date

print(avg_prices)
sum_of_prices = sum(list(map(lambda entry: entry['price'], tm_history)))
total_avg_price = sum_of_prices / len(tm_history)

for avg_price in avg_prices:
    curr_price = avg_price[2]
    diff = (curr_price - total_avg_price)
    avg_price.append(diff)

save_json(avg_prices, '../tmp/avg_prices.json')
