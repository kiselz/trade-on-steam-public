from ...tm_market.tm_market_api import TmMarketApi
from ..lis_skins import LisSkins
from ..models import *
from ....utils import save_json
from datetime import datetime


USD_TO_RUB_RATE = 80
TM_MARKET_WITHDRAW_FEE = 0.05


def get_profit_overview(username: str, start_dt: datetime, end_dt: datetime):
    lis_skins = LisSkins(username)

    start_unix_time = int(start_dt.timestamp())
    end_unix_time = int(end_dt.timestamp())
    q = MarketHistoryRequestQuery(start_unix_time=start_unix_time, end_unix_time=end_unix_time)

    r = lis_skins.get_skin_purchase_history(q)
    buy_prices: dict[str, list[float]] = {}
    for purchase in r.data:
        for skin in purchase.skins:
            # convert to 1/10th of a cent (to match tm market)
            price = skin.price * 1000
            buy_prices.setdefault(skin.name, []).append(price)

    avg_buy_prices: dict[str, float] = {}
    for hash_name, prices in buy_prices.items():
        avg_price = sum(prices) / len(prices)
        avg_buy_prices[hash_name] = avg_price
    
    tm = TmMarketApi(username)
    tm_history = tm.get_operation_history(start_unix_time, end_unix_time, 'csgo')
    tm_sells = list(filter(lambda entry: entry['event'] == 'sell', tm_history))
    sell_prices: dict[str, list[int]] = {}
    for sell in tm_sells:
        hash_name = sell['market_hash_name']
        price = int(sell['received'])
        currency = sell['currency']
        if currency == 'RUB':
            price /= USD_TO_RUB_RATE
            price = int(price * 10)

        sell_prices.setdefault(hash_name, []).append(price)

    avg_sell_prices: dict[str, float] = {}
    for hash_name, prices in sell_prices.items():
        avg_price = sum(prices) / len(prices)
        avg_sell_prices[hash_name] = (1 - TM_MARKET_WITHDRAW_FEE) * avg_price


    profits_info = {}
    for hash_name, avg_buy_price in avg_buy_prices.items():
        if hash_name not in avg_sell_prices:
            continue

        avg_sell_price = avg_sell_prices[hash_name]
        roi = (avg_sell_price - avg_buy_price) / avg_buy_price * 100
        sales_count = min(len(buy_prices[hash_name]), len(sell_prices[hash_name]))
        avg_profit = avg_sell_price - avg_buy_price
        total_profit = avg_profit * sales_count

        info = {
            'hash_name': hash_name,
            'avg_profit': avg_profit,
            'total_profit': total_profit,
            'roi': roi,
            'sales_count': sales_count,
        }
        profits_info[hash_name] = info

    filename = f'profits_info_{start_dt.strftime("%d%m%Y")}_{end_dt.strftime("%d%m%Y")}.json'
    filepath = f'api/lis_skins/info/{filename}'
    print(f'done, saving data to src/api/lis_skins/info/{filename}')
    save_json(profits_info, filepath)

if __name__ == '__main__':
    start_dt = datetime(year=2025, month=6, day=1)
    end_dt = datetime(year=2025, month=7, day=1)

    get_profit_overview('chatthong', start_dt, end_dt)
