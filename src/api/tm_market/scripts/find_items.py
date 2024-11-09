from ..tm_market_api import TmMarketApi
from ....db.db import Database
from ...steam.enums import AppIds
from ....utils import save_json, open_json
from datetime import datetime


# night time is a period between 0:00 and 5:59 (inclusive)
NIGHT_PERIOD_HRS = range(0, 6)

def find_night_items():
    """
    Night items are such items that have increased price during a night
    in comparison to the daily price
    """
    tm = TmMarketApi()
    db = Database()

    hash_names = db.get_hash_names()
    night_items = []
    try:
        for index, hash_name in enumerate(hash_names):
            history = tm.get_item_sales(AppIds.CSGO.value, hash_name)

            night_history = list(filter(
                lambda entry: datetime.fromtimestamp(entry['time']).hour in NIGHT_PERIOD_HRS, history)
            )
        
            day_history = list(filter(
                lambda entry: datetime.fromtimestamp(entry['time']).hour not in NIGHT_PERIOD_HRS, history)
            )

            # last month
            last_month_night_history = tm.filter_history(night_history, 'month')
            last_month_night_avg_price = tm.get_avg_price(last_month_night_history)

            last_month_day_history = tm.filter_history(day_history, 'month')
            last_month_day_avg_price = tm.get_avg_price(last_month_day_history)

            if last_month_day_avg_price != 0:
                last_month_night_advantage = (last_month_night_avg_price / last_month_day_avg_price) * 100
            else:
                last_month_night_advantage = 0

            # last week
            last_week_night_history = tm.filter_history(night_history, 'week')
            last_week_night_avg_price = tm.get_avg_price(last_week_night_history)

            last_week_day_history = tm.filter_history(day_history, 'week')
            last_week_day_avg_price = tm.get_avg_price(last_week_day_history)

            if last_week_day_avg_price != 0:
                last_week_night_advantage = (last_week_night_avg_price / last_week_day_avg_price) * 100
            else:
                last_week_night_advantage = 0

            item_info = {
                'hash_name': hash_name,
                'last_month_day_avg_price': last_month_night_avg_price,
                'last_month_night_avg_price': last_month_night_avg_price,
                'last_week_day_avg_price': last_week_night_avg_price,
                'last_week_night_avg_price': last_week_night_avg_price,
                'last_month_night_advantage': last_month_night_advantage,
                'last_week_night_advantage': last_week_night_advantage,
            }
            night_items.append(item_info)

            print(f'[{index}/{len(hash_names)}] Added info about {hash_name}')

    except (Exception, KeyboardInterrupt) as e:
        print(f'error: {e}')
    finally:
        print('done, saved data to api/tm_market/info/night_items.json')
        night_items.sort(key=lambda info: info['last_month_night_advantage'], reverse=True)
        save_json(night_items, "api/tm_market/info/night_items.json")

def filter_night_items(include_item_conditions):
    night_items = open_json("api/tm_market/info/night_items.json")
    night_items = list(filter(include_item_conditions, night_items))

    print('done, saved data to api/tm_market/info/filtered_night_items.json')
    save_json(night_items, "api/tm_market/info/filtered_night_items.json")

if __name__ == "__main__":
    find_night_items()

    include_item_conditions = lambda entry: entry['last_month_day_avg_price'] >= 5000
    filter_night_items(include_item_conditions)

