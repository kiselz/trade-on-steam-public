from ....db.db import Database
from ...tm_market.tm_market_api import TmMarketApi
from ..csfloat import Csfloat, GetSalesGraphResponse
from ..csfloat_proxy_request import CsfloatProxyRequest
from datetime import datetime, timedelta
from ....utils import save_json
import time


def calculate_weekly_rois(
        hash_name: str, 
        tm: TmMarketApi, 
        tm_history: list, 
        csfloat_history: GetSalesGraphResponse,
) -> list[float]:
    rois = []

    if len(csfloat_history) == 0:
        return rois

    # window contains 8 days
    WINDOW_SIZE_TIMEDELTA = timedelta(days=8)
    
    window_end_dt = csfloat_history[0].day
    window_start_dt = window_end_dt - WINDOW_SIZE_TIMEDELTA
    windowed_tm_history = tm.filter_history(tm_history, 'timestamp', 
                                            int(window_end_dt.timestamp()), 
                                            int(window_start_dt.timestamp()))

    while len(windowed_tm_history) != 0:
        tm_avg_price = tm.get_avg_price(windowed_tm_history) # in cents

        # buying from csloat happens one week earlier
        windowed_csfloat_history = list(filter(
                lambda entry: (window_start_dt - WINDOW_SIZE_TIMEDELTA) <= entry.day <= window_start_dt,
                csfloat_history
        ))
        if len(windowed_csfloat_history) == 0:
            break

        csfloat_prices = list(map(
            lambda entry: entry.avg_price * entry.count,
            windowed_csfloat_history
        ))
        csfloat_total_price = sum(csfloat_prices)

        csfloat_sales = list(map(
            lambda entry: entry.count,
            windowed_csfloat_history
        ))
        csfloat_sales_count = sum(csfloat_sales)


        csfloat_avg_price = csfloat_total_price / csfloat_sales_count
        roi = (tm_avg_price - csfloat_avg_price) / csfloat_avg_price * 100
        rois.append(roi)


        window_start_dt -= WINDOW_SIZE_TIMEDELTA
        window_end_dt -= WINDOW_SIZE_TIMEDELTA
        windowed_tm_history = tm.filter_history(tm_history, 'timestamp', 
                                                int(window_end_dt.timestamp()), 
                                                int(window_start_dt.timestamp()))

    return rois


def find_good_items_for_tm(username: str):
    MIN_GOOD_ROI = 25

    tm = TmMarketApi(username, create_cloud_scraper=True)
    csfloat = CsfloatProxyRequest('httpx', username)
    # csfloat = Csfloat(username)
    db = Database()

    filtered_hash_names: list[str] = []
    for hash_name in db.get_hash_names():
        tm_market_info = db.get_tm_market_info(hash_name)
        if tm_market_info is None:
            print(f'no tm market info for {hash_name}')
            continue
        sell_rate = tm_market_info[3]
        sell_price = tm_market_info[4]

        if sell_rate >= 5 and sell_price >= 40000:
            filtered_hash_names.append(hash_name)
    
    print(f'len(filtered hash names) = {len(filtered_hash_names)}')

    good_items = []
    for hash_name in filtered_hash_names:
        tm_history = tm.get_item_latest_sales('csgo', hash_name)

        csfloat_history = csfloat.get_sales_graph(hash_name)

        now = datetime.now()
        end_ts = int(now.timestamp())

        start_dt = now - timedelta(days=180)
        start_ts = int(start_dt.timestamp())
        tm_history = tm.filter_history(tm_history, 'timestamp', end_ts, start_ts)

        rois = calculate_weekly_rois(hash_name, tm, tm_history, csfloat_history)
        rois_sum = sum(rois)
        rois_len = len(rois)
        avg_roi = 0 if rois_len == 0 else rois_sum / rois_len

        csfloat_url = csfloat.get_market_url(hash_name)
        tm_url = TmMarketApi.get_market_url(730, hash_name)

        print(f'[{hash_name}]: avg roi = {avg_roi}')

        skin_info = {
            'hash_name': hash_name,
            'csfloat_url': csfloat_url,
            'tm_market_url': tm_url,
            'avg_roi': avg_roi,
            'rois': rois,
        }
        if avg_roi >= MIN_GOOD_ROI:
            good_items.append(skin_info)

        time.sleep(1)

    good_items.sort(key=lambda item: item['avg_roi'], reverse=True)
    print('saved good items to api/csfloat/info/tm_good_items.json')
    save_json(good_items, 'api/csfloat/info/tm_good_items.json')


if __name__ == '__main__':
    find_good_items_for_tm('')
