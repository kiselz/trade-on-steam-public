from ..models.request_models import MarketInfoRequestQuery
from ....utils import open_json, save_json
from ..lis_skins import LisSkins
from ...steam.steam_api import SteamApi
from ...tm_market.tm_market_api import TmMarketApi
from ....db.db import Database
from ..models import MarketSearchRequestQuery, MarketBuyRequestBody
from ...steam.tradeoffer_manager import TradeOfferManager
from ...steam.enums import AppIds
from ....googledocs.googledocs import update_trading_item
from datetime import datetime
import math
import time
import traceback


USD_TO_RUB_RATE = 80
MINIMUM_DISCOUNT = 30


def auto_buy_for_tm(username: str):
    lis_skins = LisSkins(username)
    steam = SteamApi(username)
    partner, token = steam.get_partner_and_token()
    inventory = steam.get_user_inventory(AppIds.CSGO.value, 2)
    inv_hash_names = list(inventory.keys())

    falling_items = open_json('api/steam/info/falling_items.json')
    db = Database()

    trade_offer_manager = TradeOfferManager(username)

    get_orders_count_until_target_price = lambda target_price, sell_orders: \
        len(list(filter(lambda order: int(order['price']) <= target_price, sell_orders)))

    purchase_ids = []
    purchased_skins_info = [] 
    for item in falling_items:
        hash_name = item['market_hash_name']
        tm_last_month_daily_sale_rate = item['tm_last_month_daily_sale_rate']
        tm_last_month_daily_sale_rate -= item['tm_market_supply_7d'] / 7 # account for a new supply
        if hash_name in inv_hash_names:
            print(f'"{hash_name}" already in the inventory, skipping')
            continue

        steam_last_week_avg_price = db.get_steam_last_week_avg_price(hash_name)
        if steam_last_week_avg_price is None:
            print(f'no steam last week avg price was found in db for "{hash_name}"')
            continue
        steam_last_week_avg_price *= 10 # convert to 1/10th of a cent

        # get the last saved orders
        tm_sell_orders_id = db.get_tm_sell_orders(hash_name, 1)[0]
        ts = tm_sell_orders_id['ts']
        tm_sell_orders_datetime = datetime.fromtimestamp(ts)
        print(f'tm sell orders were updated last time on {tm_sell_orders_datetime}')
        tm_sell_orders = db.get_tm_sell_orders_by_ids([tm_sell_orders_id['sell_orders_ids']])


        query = MarketSearchRequestQuery(
            game='csgo',
            names=[hash_name]
        )
        r = lis_skins.search_skins(query)
        # maybe it's redundant because it's already sorted...
        r.data.sort(key=lambda skin: skin.price)

        buy_count, total_buy_price = 0, 0
        for skin in r.data:
            if skin.name != hash_name:
                continue

            price = skin.price # in usd
            balance_response = lis_skins.get_balance()
            balance = balance_response.data['balance']
            if price > balance:
                print(f'[{hash_name}] not enough balance to buy the skin (price = {price}, balance = {balance})')
                break
            price *= 1000 # convert to 1/10th of a cent

            # for which price I would like to sell the item on tm market
            tm_sell_target_price = price * 1.2
            tm_orders_count = get_orders_count_until_target_price(tm_sell_target_price, tm_sell_orders)
            days_until_target_price = math.ceil(tm_orders_count / tm_last_month_daily_sale_rate)
            if days_until_target_price > 8:
                print(f'[{hash_name}] too much orders on tm market, skipping it')
                break

            discount = (steam_last_week_avg_price - price) / price * 100
            if discount < MINIMUM_DISCOUNT:
                print(f'[{hash_name}] discount relative to steam last week avg price = {discount}, min discount = {MINIMUM_DISCOUNT}')
                break
            
            body = MarketBuyRequestBody(
                ids=[skin.id],
                partner=partner,
                token=token
            )
            try:
                buy_response = lis_skins.buy_item(body)
            except Exception as e:
                traceback.print_exc()
                print(f'did not manage to buy {hash_name}, error: {e}')
                continue
            purchase_ids.append(buy_response.data.purchase_id)

            buy_count += 1
            total_buy_price += price

        if buy_count != 0:
            lis_skins_url = LisSkins.get_market_url(hash_name, AppIds.CSGO)
            tm_market_url = TmMarketApi.get_market_url(AppIds.CSGO.value, hash_name)
            avg_buy_price = int(total_buy_price / buy_count / 10)
            tm_sell_price = int(avg_buy_price * 1.2)
            skin_info = {
                    'hash_name': hash_name,
                    'avg_buy_price': avg_buy_price,
                    'tm_sell_target_price': tm_sell_price,
                    'lis_skins_url': lis_skins_url,
                    'steam_url': SteamApi.get_market_url(AppIds.CSGO.value, hash_name),
                    'tm_url': tm_market_url
            }
            purchased_skins_info.append(skin_info)
            update_trading_item(hash_name, AppIds.CSGO, f'{avg_buy_price}', lis_skins_url, 
                                f'{tm_sell_price}', tm_market_url, 'lis_skins-tm_market', username)
            print(f'bought {hash_name}, avg price = {avg_buy_price}, buy count = {buy_count}')
    
    # TODO: what if I buy a locked skin? Obviously a tradeoffer can't be created...

    # wait for site to create all trades
    print('waiting for lis skins to create all offers')
    trade_offer_ids: dict[str, bool] = {}
    while True:
        query = MarketInfoRequestQuery(
                custom_ids=[],
                purchase_ids=purchase_ids
        )
        info = lis_skins.get_purchased_skins_info(query)
        for purchase in info.data:
            for skin in purchase.skins:
                if skin.steam_trade_offer_id is not None:
                    trade_offer_ids[skin.steam_trade_offer_id] = True

        if len(trade_offer_ids) == len(purchase_ids):
            # all trade offers are created
            break
        else:
            print(f'still not all offers created, waiting for 1 minute...')
            time.sleep(60)

    for trade_offer_id in trade_offer_ids:
        trade_offer_manager.accept_trade_offer(trade_offer_id)
        time.sleep(1)

    print('saved info about bought items at api/lis_skins/bought_for_tm_items.json')
    save_json(purchased_skins_info, 'api/lis_skins/info/bought_for_tm_items.json')

if __name__ == '__main__':

    auto_buy_for_tm('chatthong')
