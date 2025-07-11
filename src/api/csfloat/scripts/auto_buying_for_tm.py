from ....db.db import Database
from ..csfloat import Csfloat, GetListingsQuery
from ...tm_market.tm_market_api import TmMarketApi
from ....utils import open_json, save_json, get_last_modification_date
from datetime import datetime, timedelta
import time


def auto_buying_for_tm(username: str):
    tm = TmMarketApi(username, create_cloud_scraper=True)
    cs = Csfloat(username)


    filename = '../../go-analyzer/low_supplies_skins.json'
    skins = open_json(filename)
    skins_to_buy = []
    for skin in skins:
        hash_name = skin['Hash_name']
        history = tm.get_item_latest_sales('csgo', hash_name)

        now = datetime.now()
        end_ts = int(now.timestamp())

        start_dt = now - timedelta(days=30)
        start_ts = int(start_dt.timestamp())

        filtered_history = tm.filter_history(history, 'timestamp', end_ts, start_ts)
        tm_avg_price = tm.get_avg_price(filtered_history) # cents

        # orders = cs.get_buy_orders_by_hash_name(hash_name)
        # if len(orders) == 0:
        #     print(f'no buy orders for {hash_name} on csfloat')
        #     continue
        # max_buy_order_price = orders[0].price
        # buy_orders_roi = (tm_avg_price - max_buy_order_price) / max_buy_order_price * 100

        q = GetListingsQuery(sort_by='lowest_price')
        listings = cs.get_listings_by_hash_name(hash_name, q)
        if listings is None or len(listings.data) == 0:
            print(f'no listings was found for {hash_name}')
            continue
        min_listing_price = listings.data[0].price
        roi = (tm_avg_price - min_listing_price) / min_listing_price * 100
        csfloat_url = cs.get_market_url(hash_name)

        skin = {**skin, 'csfloat_url': csfloat_url, 'csfloat_min_listing_price': min_listing_price, 'roi': roi}
        print(f'{hash_name}: roi = {roi}')

        if roi >= 20:
            skins_to_buy.append(skin)
            print(f'this one {hash_name} should be bought')
        else:
            print(f'this one {hash_name} is bad')

        time.sleep(1)

    skins_to_buy.sort(key=lambda skin: skin['roi'], reverse=True)
    
    filename = 'api/csfloat/info/buy_low_supplies_skins.json'
    print(f'done, saving data to {filename}')
    save_json(skins_to_buy, filename)


if __name__ == '__main__':
    auto_buying_for_tm('chatthong')
