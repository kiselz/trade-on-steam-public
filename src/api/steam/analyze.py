"""
Analyze price graph on steam
"""
from .steam_api import SteamApi
from ...db.db import Database
from datetime import datetime, timedelta
from ...utils import save_json


def count_weekly_prices(steam_history: list) -> list[float]:
    """
    Count for each week the avg price. 
    The first element of returned array is weekly price of the most recent week
    """
    end_dt = datetime.strptime(steam_history[-1][0], '%b %d %Y %H: +0')
    start_dt = datetime.strptime(steam_history[0][0], '%b %d %Y %H: +0')
    curr_dt = end_dt

    weekly_prices = []

    while curr_dt > start_dt:
        curr_ts = int(curr_dt.timestamp())
        week_ago = curr_dt - timedelta(days=7)
        week_ago_ts = int(week_ago.timestamp())
        weekly_history = SteamApi.static_filter_history(steam_history, 'timestamp', week_ago_ts, curr_ts)
        weekly_avg_price = SteamApi.static_calculate_avg_price(weekly_history)
        weekly_prices.append(weekly_avg_price[0])

        curr_dt -= timedelta(days=7)
    
    return weekly_prices

def find_low_valued_skins():
    """
    In the last 6 months
    """
    low_valued_skins = []
    db = Database()
    hash_names = db.get_hash_names()
    for hash_name in hash_names:
        steam_history = db.get_steam_sell_history(hash_name)
        if type(steam_history) != list:
            print(f'[{hash_name}] type of steam history is not list')
            continue

        now = datetime(year=2025, month=5, day=27)
        half_year_ago = now - timedelta(days=180)
        steam_history = SteamApi.static_filter_history(steam_history, 'timestamp', int(half_year_ago.timestamp()), int(now.timestamp()))

        if len(steam_history) == 0:
            print(f'[{hash_name}] len(steam_sell_history) = 0')
            continue

        print(f'filtered steam history: {steam_history}')

        print(f'counting weekly prices for {hash_name}...')
        weekly_prices = count_weekly_prices(steam_history)
        if len(weekly_prices) == 0:
            print(f'[{hash_name}] len(weekly_prices) = 0')
            continue
        print(f'weekly prices: {weekly_prices}')
        min_weekly_price = min(weekly_prices)
        current_weekly_price = weekly_prices[0]

        # difference between current weekly price and the minimal one in percentages
        if min_weekly_price == 0:
            print(f'[{hash_name}] min weekly price = 0')
            continue

        diff = abs(min_weekly_price - current_weekly_price) / min_weekly_price * 100
        if diff <= 3:
            skin_info = {
                'hash_name': hash_name,
                'steam_url': SteamApi.get_market_url(730, hash_name)
            }
            low_valued_skins.append(skin_info)
            print(f'this is a good one! {hash_name}')

    print(f'count of low valued skins: {len(low_valued_skins)}')
    print('saving to api/steam/info/low_valued_skins.json')
    save_json(low_valued_skins, 'api/steam/info/low_valued_skins.json')


if __name__ == '__main__':
    find_low_valued_skins()
