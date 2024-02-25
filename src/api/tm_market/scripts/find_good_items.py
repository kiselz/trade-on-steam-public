from ....db.db import Database
from ..tm_market_api import TmMarketApi
from ...steam.steam_api import SteamApi
from datetime import datetime, timedelta
from ....utils import open_json, save_json
import pytz


def find_good_items(app_id: int):
    db = Database() 
    tm = TmMarketApi()
    steam = SteamApi()

    items_info = [] 
    hash_names = db.get_hash_names()
    for index, hash_name in enumerate(hash_names[:]):
        steam_sell_history = db.get_steam_sell_history(hash_name)
        if steam_sell_history is None:
            print(f'[{index}/{len(hash_names)-1}] No steam sell history for {hash_name}')
            continue
        
        steam_last_week_avg_price = db.get_steam_last_week_avg_price(hash_name)

        tm_sell_history = db.get_tm_sell_history(hash_name)[::-1]
        if len(tm_sell_history) == 0:
            print(f'[{index}/{len(hash_names)-1}] No tm sell history for {hash_name}')
            continue
        tm_last_week_avg_price = None
        tm_last_week_daily_sale_rate = db.get_tm_last_week_daily_sale_rate(hash_name)

        tm_url = TmMarketApi.get_market_url(app_id, hash_name)
        steam_url = SteamApi.get_market_url(app_id, hash_name)

        items_info.append({
            'hash_name': hash_name,
            'steam_url': steam_url,
            'steam_last_week_avg_price': steam_last_week_avg_price,
            'tm_url': tm_url,
            'tm_last_week_avg_price': tm_last_week_avg_price,
            'tm_last_week_daily_sale_rate': tm_last_week_daily_sale_rate,
            'roi': []
        })

        week_delta = timedelta(days=7)
        start_date = datetime.fromtimestamp(tm_sell_history[0]['time'])
        end_date = datetime.fromtimestamp(tm_sell_history[-1]['time'])
        while start_date <= end_date:
            next_week_date = start_date + week_delta
            last_week_date = start_date - week_delta

            # calculate tm avg price
            filtered_tm_sell_history = tm.filter_history(tm_sell_history, 'timestamp', next_week_date.timestamp(), start_date.timestamp())
            # print(f'tm sell history: {filtered_tm_sell_history}')
            avg_tm_price = 0
            for sale in filtered_tm_sell_history:
                avg_tm_price += int(sale['price'] * 100)
            
            if len(filtered_tm_sell_history) != 0:
                avg_tm_price /= len(filtered_tm_sell_history)
            avg_tm_price = TmMarketApi.get_price_with_fee(avg_tm_price)
            tm_last_week_avg_price = avg_tm_price
            # print(f'avg tm price = {avg_tm_price}')

            # calculate steam avg price
            filtered_steam_sell_history = steam.filter_history(steam_sell_history, 'timestamp', last_week_date.timestamp(), start_date.timestamp())
            # print(f'steam sell history: {filteed_steam_sell_history}')
            steam_price_total = 0
            steam_volume_total = 0
            for sale in filtered_steam_sell_history:
                volume = int(sale[2])
                steam_volume_total += volume
                steam_price_total += sale[1] * 100 * volume
            
            # print(f'steam volume total: {steam_volume_total}')
            # print(f'steam price total: {steam_price_total}')
            if steam_volume_total != 0:
                avg_steam_price = steam_price_total / steam_volume_total
            else:
                avg_steam_price = 0
            # print(f'avg steam price = {avg_steam_price}')

            if avg_steam_price != 0:
                roi = (avg_tm_price - avg_steam_price) / avg_steam_price * 100
            else:
                roi = 0
            items_info[-1]['roi'].append(roi)

            start_date += week_delta

        if len(items_info[-1]['roi']) != 0:
            avg_roi = sum(items_info[-1]['roi']) / len(items_info[-1]['roi'])
        else:
            avg_roi = 0
        
        items_info[-1]['tm_last_week_avg_price'] = tm_last_week_avg_price
        items_info[-1]['avg_roi'] = avg_roi
        print(f'[{index}/{len(hash_names)-1}] Added info about {hash_name}')
    items_info.sort(key=lambda info: info['avg_roi'], reverse=True)
    save_json(items_info, 'api/tm_market/info/good_items.json')


def filter_items(filter_item_conditions):
    items_info = open_json('api/tm_market/info/good_items.json')

    filtered_items_info = list(filter(filter_item_conditions, items_info))
    save_json(filtered_items_info, 'api/tm_market/info/filtered_good_items.json')
        
if __name__ == "__main__":
    # find_good_items(730)

    week_count = 5
    filter_item_conditions = lambda item: item['avg_roi'] <= 500 and \
                                          item['tm_last_week_daily_sale_rate'] >= 5 and \
                                          item['tm_last_week_avg_price'] >= 5000 and \
                                          len(item['roi']) >= week_count and \
                                          sum(list(map(lambda roi: roi < -10, item['roi'][-1:-week_count-1:-1]))) == week_count and \
                                          max(item['roi']) >= 50
    filter_items(filter_item_conditions)