from .tm_market_api import TmMarketApi
from ..steam.steam_api import SteamApi
from ..steam.enums import AppIds
from .enums import WebSocketCurrency
from ..steam.enums import AppIds
from centrifuge import Client, SubscriptionEventHandler, SubscribingContext, SubscribedContext, UnsubscribedContext, PublicationContext, JoinContext, LeaveContext, SubscriptionErrorContext
from ...utils import open_json
from datetime import datetime
import asyncio


SERVER_URL = 'wss://wsprice.csgo.com/connection/websocket'
MIN_ROI = 40
MIN_LAST_MONTH_SALES_COUNT = 300
MIN_ITEM_PRICE = 1000
BALANCE_THRESHOLD = 10000


tm = TmMarketApi()
balance = tm.get_balance()
currency = WebSocketCurrency.RUB
app_id = AppIds.CSGO
channel_name = f'public:items:{app_id.value}:{currency.name.lower()}'
print(f'channel name: {channel_name}')

NAMES_DICT = tm.open_names_dict()

steam = SteamApi()
steam_prices = steam.get_price_table(730)
# steam prices with fee included
steam_prices = { hash_name: SteamApi.get_seller_receive_price(price) for hash_name, price in steam_prices.items()}

# hash_name -> sale_info
STEAM_SALES_INFO_CACHE = {}

total_spent_balance = 0
bought_hash_names = []



class ItemNewPriceHandler(SubscriptionEventHandler):

    async def on_subscribing(self, ctx: SubscribingContext) -> None:
        print("subscribing:", ctx)
    
    async def on_subscribed(self, ctx: SubscribedContext) -> None:
        print("subscribed:", ctx)
    
    async def on_unsubscribed(self, ctx: UnsubscribedContext) -> None:
        print("unsubscribed:", ctx)
    
    async def on_publication(self, ctx: PublicationContext) -> None:
        global balance, total_spent_balance, BALANCE_THRESHOLD, BALANCE_THRESHOLD
        
        number_of_tasks = len(asyncio.all_tasks(asyncio.get_running_loop()))
        print(f'asyncio number of tasks: {number_of_tasks}')

        data = ctx.pub.data
        
        name_id = str(data['name_id'])
        if name_id not in NAMES_DICT:
            print(f'name id = {name_id} not in NAMES DICT')
            return

        hash_name = NAMES_DICT[name_id]
        price = int(float(data['price']) * 100)
        order_id = int(data['id'])

        if price < MIN_ITEM_PRICE:
            print(f'bad item {hash_name}: price = {price}')
            return

        if hash_name not in steam_prices:
            print(f'bad item {hash_name}: not currently listed on the market')
            return

        steam_price = steam_prices[hash_name]
        roi = (steam_price - price) / price * 100
        if roi < MIN_ROI:
            print(f'bad item {hash_name}: curr roi = {roi}')
            return


        if hash_name not in STEAM_SALES_INFO_CACHE:
            steam_sale_info = steam.get_sale_info(730, hash_name)
            STEAM_SALES_INFO_CACHE[hash_name] = steam_sale_info
        else:
            steam_sale_info = STEAM_SALES_INFO_CACHE[hash_name]

        last_month_avg_price = SteamApi.get_seller_receive_price(steam_sale_info['last_month_avg_price'])
        last_month_sale_count = steam_sale_info['last_month_sales_count']
        last_month_roi = (last_month_avg_price - price) / price * 100

        release_datetime = steam.get_item_release_date(AppIds.CSGO, hash_name, steam_sale_info['history'])
        now_datetime = datetime.now()

        if (now_datetime - release_datetime).days < 180:
            print(f'bad item {hash_name}: it was recently released')
            return

        if last_month_roi < MIN_ROI:
            print(f'bad item {hash_name}: last month roi = {last_month_roi}')
            return

        if last_month_sale_count < MIN_LAST_MONTH_SALES_COUNT:
            print(f'bad item {hash_name}: last month sales count = {MIN_LAST_MONTH_SALES_COUNT}')
            return

        if price > balance:
            print(f'bad item {hash_name}: price = {price}, curr balance = {balance}')
            return

        # all checks are passed from now on
        buy_count = int(steam_sale_info['last_month_sales_count'] / 30)
        tm_orders = tm.get_item_sell_orders('csgo', hash_name)
        tm_orders = list(filter(
            lambda order: order['price'] != 0 and ((last_month_avg_price - order['price']) / order['price'] * 100 >= MIN_ROI), 
            tm_orders))
        if last_month_avg_price <= steam_price and \
            last_month_sale_count >= MIN_LAST_MONTH_SALES_COUNT and len(tm_orders) > 0 and \
            (now_datetime - release_datetime).days >= 180:

            print(f'buying {hash_name} (last month roi = {last_month_roi}, last month sales count = {last_month_sale_count})')

            index = 0
            while buy_count > 0 and index < len(tm_orders) and balance >= BALANCE_THRESHOLD: 
                curr_buy_count = min(tm_orders[index]['is_tradable_amount'], buy_count)
                curr_price = tm_orders[index]['price']
                curr_buy_count = min(curr_buy_count, int(balance / curr_price))
                if curr_buy_count == 0:
                    break

                print(f'Buying {hash_name}: {curr_buy_count}x')
                for _ in range(curr_buy_count):
                    tm.buy_item(app_id, hash_name, curr_price)

                balance -= curr_price * curr_buy_count
                total_spent_balance += curr_price * curr_buy_count
                buy_count -= curr_buy_count
                index += 1
        else:
            print(f'not buying {hash_name}')
        print(f'total spent balance: {total_spent_balance}')
        # tm.buy_item(AppIds.CSGO, hash_name, price, order_id)
        # balance -= price



    async def on_join(self, ctx: JoinContext) -> None:
        print("join:", ctx)
    
    async def on_leave(self, ctx: LeaveContext) -> None:
        print("leave:", ctx)
    
    async def on_error(self, ctx: SubscriptionErrorContext) -> None:
        print("subscription error:", ctx)

async def get_new_token():
    global tm
    return tm.get_ws_token()


client = Client(
            SERVER_URL,
            get_token=get_new_token,
)
sub = client.new_subscription(
        channel=channel_name,
        events=ItemNewPriceHandler()
)


def test_websocket():
    async def subscribe():
        await client.connect()
        await sub.subscribe()

    asyncio.ensure_future(subscribe())
    loop = asyncio.get_event_loop()
    loop.run_forever()


if __name__ == '__main__':
    test_websocket()
