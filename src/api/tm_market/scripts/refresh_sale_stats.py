import time
import concurrent.futures
from ..tm_market_api import TmMarketApi
from ....db.db import Database
from datetime import datetime


def refresh_db():
    """
    Add to db sale info (avg price, sale rate, history, orders, url) of skins on tm market
    Sell orders are saved with asset ids to ensure the correctness of supply's calculation
    """
    
    start_time = datetime.now()
    tm_market = TmMarketApi()
    db = Database()

    START_INDEX = 0 
    hash_names = db.get_hash_names()[START_INDEX:]

    """"""
    def process_item(hash_name, index):
        history = tm_market.get_item_latest_sales('csgo', hash_name)
        last_week_history = tm_market.filter_history(history, 'week')
        if len(last_week_history) == 0:
            daily_sale_rate = tm_market_price = 0
        else:
            daily_sale_rate = tm_market.get_sales_per_day(last_week_history, 7)
            tm_market_price = tm_market.get_avg_price(last_week_history)
        
        tm_market_url = TmMarketApi.get_market_url(730, hash_name)
        
        ts = int(time.time())
        db.add_tm_market_info(
            hash_name,
            daily_sale_rate,
            tm_market_price,
            ts,
            tm_market_url,
            history,
            -1
        )
        # db.add_tm_market_sell_orders(hash_name, sell_orders, ts)
        print(f'[{index+START_INDEX}] Added info about {hash_name} to db')
    """"""
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        futures = []
        for index, hash_name in enumerate(hash_names):
            #futures.append(executor.submit(process_item, hash_name, index))
            #time.sleep(1.5)
            process_item(hash_name, index)
        
    
    end_time = datetime.now()
    work_time_seconds = (end_time - start_time).total_seconds()
    work_time_hours = int(work_time_seconds / 3600) 
    work_time_minutes = int((work_time_seconds % 3600) / 60)
    work_time_seconds =  (work_time_seconds % 3600) % 60
    print(f'Method worked for {work_time_hours} hours {work_time_minutes} mins and {work_time_seconds} seconds')

if __name__ == "__main__":
    refresh_db()
