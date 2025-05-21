from ..tm_market_api_with_proxy import TmMarketApiWithProxy
from ....db.db import Database
from datetime import datetime


def refresh_full_sale_history():
    tm = TmMarketApiWithProxy('cloudscraper', create_cloud_scraper=True)
    db = Database()
    hash_names = db.get_hash_names()
    hash_names_count = len(hash_names)
    for index, hash_name in enumerate(hash_names):
        sales = tm.get_item_latest_sales('csgo', hash_name)
        now = datetime.now()
        ts = int(now.timestamp())

        db.add_tm_market_full_sale_history(hash_name, sales ,ts)
        print(f'[{index}/{hash_names_count}] Added the tm full sale history for {hash_name} into the db')


if __name__ == '__main__':
    refresh_full_sale_history()
