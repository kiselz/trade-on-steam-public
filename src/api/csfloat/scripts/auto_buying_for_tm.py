from ....db.db import Database
from ..csfloat import Csfloat
from ...tm_market.tm_market_api import TmMarketApi
from ....utils import open_json, save_json
from datetime import datetime, timedelta
import time


def auto_buying_for_tm(username: str):
    tm = TmMarketApi(username, create_cloud_scraper=True)
    cs = Csfloat(username)


    skins = open_json('../../go-analyzer/low_supplies_skins.json')
    skins_to_buy = []
    for skin in skins:
        hash_name = skin['Hash_name']
        history = tm.get_item_latest_sales('csgo', hash_name)

        now = datetime.now()
        end_ts = int(now.timestamp())

        start_dt = now - timedelta(days=30)
        start_ts = int(start_dt.timestamp())

        filtered_history = tm.filter_history(history, 'timestamp', start_ts, end_ts)
        tm_avg_price = tm.get_avg_price(filtered_history) # cents

        orders = cs.get_buy_orders_by_hash_name(hash_name)
        if len(orders) == 0:
            print(f'no buy orders for {hash_name} on csfloat')
            continue

        if tm_avg_price >= orders[0].price:
            skins_to_buy.append(skin)
            print(f'this one {hash_name} should be bought')
        else:
            print(f'this one {hash_name} is bad')

        time.sleep(1)
    
    filename = 'api/csfloat/info/buy_low_supplies_skins.json'
    print(f'done, saving data to {filename}')
    save_json(skins_to_buy, filename)

if __name__ == '__main__':
    auto_buying_for_tm('chatthong')
