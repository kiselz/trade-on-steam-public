from ..api.tm_market.tm_market_api import TmMarketApi
from .models import TradingStrategy, TmMarketInfo, SteamMarketInfo, ItemInfo
from ..api.steam.steam_api import SteamApi
from ..api.steam.enums import AppIds
from ..db.db import Database
from ..api.tm_market.scripts.analyze_tm_market import calculate_supply_order_ids, calculate_supply_asset_ids
from ..utils import save_json
from datetime import datetime, timedelta
from typing import Optional


def calculate_steam_history_chars(steam: SteamApi, 
                                  history: list) -> tuple[float, float, int]:
    """
    Returns the avg price, price change, sales count for the given steam history
    """
    avg_price, sale_amount = steam.calculate_avg_price(history)
    last_price = int(float(history[-1][1]) * 100)
    price_change = (last_price - avg_price) / avg_price * 100
    return avg_price, price_change, sale_amount


def create_steam_market_info(db: Database, 
                      hash_name: str, 
                      buy_datetime: datetime) -> SteamMarketInfo | None:
    """
    Create steam info based on the hash name and buy datetime
    Returns the SteamInfo instance
    """
    steam_history = db.get_steam_sell_history(hash_name)
    if steam_history is None:
        print(f'cannot create steam info for {hash_name} - no steam sell history in db')
        return

    # assuming that the item is successfully bought during the week
    # next_week = buy_datetime + timedelta(days=7)
    # next_week_steam_history = steam.filter_history(
    #         steam_history, 'timestamp', int(buy_datetime.timestamp()), int(next_week.timestamp())
    # )
    # if len(next_week_steam_history) == 0:
    #     print(f'cannot create steam info for {hash_name}: no steam sell history in period "{buy_datetime} - {next_week}". its needed for the estimated buy price')
    #     return
    # next_week_avg_price, _ = steam.calculate_avg_price(next_week_steam_history)

    # last month
    last_month_ago = buy_datetime - timedelta(days=30)
    last_month_steam_history = SteamApi.static_filter_history(
            steam_history, 'timestamp', int(last_month_ago.timestamp()), int(buy_datetime.timestamp())
    )
    if len(last_month_steam_history) == 0:
        print(f'cannot create steam info for {hash_name}: no steam sell history in period "{last_month_ago} - {buy_datetime}"')
        return

    steam_market_last_month_avg_price, \
    steam_market_last_month_price_change, \
    steam_market_last_month_sale_amount = calculate_steam_history_chars(
            steam, last_month_steam_history
    )

    # last week
    last_week_ago = buy_datetime - timedelta(days=7)
    last_week_steam_history = SteamApi.static_filter_history(
            steam_history, 'timestamp', int(last_week_ago.timestamp()), int(buy_datetime.timestamp())
    )
    if len(last_week_steam_history) == 0:
        print(f'cannot create steam info for {hash_name}: no steam sell history in period "{last_week_ago} - {buy_datetime}"')
        return

    steam_market_last_week_avg_price, \
    steam_market_last_week_price_change, \
    steam_market_last_week_sale_amount = calculate_steam_history_chars(
            steam, last_week_steam_history
    )

    # url 
    steam_market_url = SteamApi.get_market_url(AppIds.CSGO.value, hash_name)

    steam_info = SteamMarketInfo(
            steam_market_url=steam_market_url,
            steam_market_last_week_avg_price=int(steam_market_last_week_avg_price),
            steam_market_last_week_price_change=steam_market_last_week_price_change,
            steam_market_last_week_sale_amount=steam_market_last_week_sale_amount,
            steam_market_last_month_avg_price=int(steam_market_last_month_avg_price),
            steam_market_last_month_price_change=steam_market_last_month_price_change,
            steam_market_last_month_sale_amount=steam_market_last_month_sale_amount,
    )
    return steam_info

def create_tm_market_info(db: Database, 
                          hash_name: str,
                          buy_datetime: datetime) -> TmMarketInfo | None:
    tm_market_info = db.get_tm_market_info(hash_name)
    if tm_market_info is None:
        print(f'cannot create tm market info for {hash_name}: no tm market info found in db')
        return

    # this isnt correct because i dont have the history on the buy day
    tm_sell_history = tm_market_info[1]
    tm_market_daily_sale_rate = TmMarketApi.get_sales_per_day(tm_sell_history)

    week_ago = buy_datetime - timedelta(days=9)
    week_ago_sell_orders_ids = db.get_tm_sell_orders(
            hash_name, 8, int(week_ago.timestamp()), int(buy_datetime.timestamp())
    )
    if len(week_ago_sell_orders_ids) < 8:
        print(f'cannot create tm market info for {hash_name}: not enough orders in the database. Minimum count is 8, current count = {len(week_ago_sell_orders_ids)}')
        return
    sell_orders_ids = list(map(lambda sell_order: sell_order['sell_orders_id'], week_ago_sell_orders_ids))
    week_ago_sell_orders = db.get_tm_sell_orders_by_ids(sell_orders_ids)
    week_ago_sell_orders_timestamps = list(map(lambda order: order['ts'], week_ago_sell_orders_ids))

    # the first order in the array is the order which would have been 'new' on the buy day
    sell_orders_on_buy_day = week_ago_sell_orders[0]
    sell_orders_ts_on_buy_day = week_ago_sell_orders_timestamps[0]
    week_ago_sell_orders = week_ago_sell_orders[1:]
    week_ago_sell_orders_timestamps = week_ago_sell_orders_timestamps[1:]

    supplies = [-1, -1, -1]
    dates = ['', '', '']
    for day_index, day_offset in enumerate([1, 3, 7]):
        old_orders = week_ago_sell_orders[day_offset-1]
        supply = calculate_supply_order_ids(old_orders, sell_orders_on_buy_day)
        supplies[day_index] = supply

        old_ts = week_ago_sell_orders_timestamps[day_offset-1]
        old_datetime = datetime.fromtimestamp(old_ts)
        buy_day_datetime = datetime.fromtimestamp(sell_orders_ts_on_buy_day)

        dates[day_index] = f'{old_datetime.date()} – {buy_day_datetime.date()}'

    tm_market_supply_24h, tm_market_supply_72h, tm_market_supply_7d = supplies
    tm_market_dates_24h, tm_market_dates_72h, tm_market_dates_7d = dates
    tm_market_supply_count_inaccuracy = False

    tm_market_url = TmMarketApi.get_market_url(AppIds.CSGO.value, hash_name)

    tm_market_info = TmMarketInfo(
            tm_market_url=tm_market_url,
            tm_market_supply_24h=tm_market_supply_24h,
            tm_market_supply_72h=tm_market_supply_72h,
            tm_market_supply_7d=tm_market_supply_7d,
            tm_market_dates_24h=tm_market_dates_24h,
            tm_market_dates_72h=tm_market_dates_72h,
            tm_market_dates_7d=tm_market_dates_7d,
            tm_market_daily_sale_rate=tm_market_daily_sale_rate,
            tm_market_supply_count_inaccuracy=tm_market_supply_count_inaccuracy,
            tm_market_sell_orders_on_buy_day=sell_orders_on_buy_day,
    )
    return tm_market_info

def create_item_info(db: Database, 
                     buy_datetime: datetime, 
                     hash_name: str,
                     ) -> ItemInfo:
    steam_info = create_steam_market_info(db, hash_name, buy_datetime)
    tm_market_info = create_tm_market_info(db,hash_name, buy_datetime)

    item_info = ItemInfo(
        market_hash_name=hash_name,
        tm_market_info=tm_market_info,
        steam_market_info=steam_info,
    )
    return item_info


def test_strategy(buy_datetime: datetime, strategy: TradingStrategy, *hash_names: str):
    """
    Test the given strategy. \n

    `buy_datetime (datetime)`: a date when I supposedly set buy orders \n
    `strategy (TradingStrategy)`: a function for filtering items. Returns true if an items needs to be bought and false otherwise \n
    """

    db = Database()
    steam = SteamApi()
    tm = TmMarketApi()
    if len(hash_names) == 0:
        hash_names = db.get_hash_names()
    items: list[ItemInfo] = []

    for hash_name in hash_names:
        print('hash name:', hash_name)

        item_info = create_item_info(db, buy_datetime, hash_name, steam, tm)
        items.append(item_info)

    bought_items: list[ItemInfo] = list(filter(strategy, items))
    bought_items_dicts = list(map(lambda item: item.as_dict(), bought_items))

    filename = f'test_strategies/bought_items_{buy_datetime.strftime("%Y-%m-%d")}.json'
    save_json(bought_items_dicts, filename)
    print(f'saved bought items to {filename}')

if __name__ == '__main__':
    strategy = lambda entry: entry['tm_market_info']['tm_market_daily_sale_rate'] >= 2 and \
                                            entry['steam_market_info']['steam_market_last_week_avg_price'] >= 5000 and \
                                            entry['steam_market_info']['steam_market_last_week_avg_price'] <= 1000000 and \
                                            entry['tm_market_info']['tm_market_supply_24h'] is not None and \
                                            entry['tm_market_info']['tm_market_supply_24h'] >= 0 and \
                                            entry['tm_market_info']['tm_market_supply_72h'] is not None and \
                                            entry['tm_market_info']['tm_market_supply_72h'] >= 0 and \
                                            entry['tm_market_info']['tm_market_supply_7d'] is not None and \
                                            entry['tm_market_info']['tm_market_supply_7d'] >= 0 and \
                                            entry['tm_market_info']['tm_market_supply_72h'] <= 10 and \
                                            (entry['tm_market_info']['tm_market_daily_sale_rate'] * 7 > entry['tm_market_info']['tm_market_supply_7d'] * 2) and \
                                            entry['steam_market_info']['steam_market_last_month_price_change'] <= 2 and \
                                            not entry['tm_market_info']['tm_market_supply_count_inaccuracy']
                                            # len(entry['roi']) >= 1 and \
                                            # entry['roi'][-1] < 0
                                            # entry['tm_market_daily_sale_rate'] <= 10  and \
                                            # (entry['roi'][-1] < 0 and entry['roi'][-2] < 0 and \
                                            # entry['roi'][-3] < 0 and entry['roi'][-4] < 0) and \
                                            # has_positive_roi(entry['roi'])

    buy_datetime = datetime(year=2025, month=6, day=11)
    all_items = lambda entry: True
    test_strategy(buy_datetime, all_items, 'StatTrak™ Glock-18 | Gold Toof (Battle-Scarred)')

