"""
Auto selling on tm market
Functionality:
1) get item's names and min sell prices from google docs
2) put items on sale if they aren't
3) assure that items on sale are 1st in sell orders (if it's possible)
"""
import time
import traceback
from threading import Thread
from ..tm_market_api import TmMarketApi
from ....googledocs.googledocs import get_trading_items
from ...steam.tradeoffer_manager import TradeOfferManager

tm_market_default = TmMarketApi()

def clear(items_status):
    """
    Clear item ids sellable and item ids on sale
    """
    for hash_name in items_status['items']:
        item = items_status['items'][hash_name]
        
        item['item_ids_sellable'].clear()
        item['item_ids_on_sale'].clear()
        item['status'] = 1

def refresh(items_status):
    """
    Refresh item ids sellable and item ids on sale
    """
    clear(items_status)
    
    sellable_items = []
    items_on_sale = []
    for tm_market in items_status['accounts'].values():
        for platform in items_status['platforms']:
            # when no such items, the list is empty
            try:
                inventory_items = tm_market.get_sellable_items(platform)['items']
                sellable_items.extend(inventory_items)
            except Exception as e:
                traceback.print_exc()
                print(f'error happened when trying to get sellable items, error: {e}')

            # when no such items, the site returns null
            try:
                sale_items = tm_market.get_items_on_sale(platform)['items']
                if sale_items is not None:
                    items_on_sale.extend(sale_items)
            except Exception as e:
                traceback.print_exc()
                print(f'error happened when trying to get items on sale, error: {e}')

    for item in sellable_items:
        hash_name = item['market_hash_name']
        if hash_name in items_status['items'].keys():
            items_status['items'][hash_name]['item_ids_sellable'].append(item['id'])
            items_status['items'][hash_name]['status'] = 2
        else:
            print(f'{hash_name}: not in google docs')

    for item in items_on_sale:
        hash_name = item['market_hash_name']
        if hash_name in items_status['items'].keys():
            items_status['items'][hash_name]['item_ids_on_sale'].append(item['item_id'])

            price = item['price']
            if type(price) == int:
                price *= 1000
            else:
                # parse the whole and fractional parts separately to avoid float's miscalculations
                price_str = str(price)
                whole_str, fractional_str = price_str.split('.')
                if len(fractional_str) == 1:
                    fractional = int(fractional_str) * 100
                elif len(fractional_str) == 2:
                    fractional = int(fractional_str) * 10
                else:
                    fractional = int(fractional_str)
                price = int(whole_str) * 1000 + fractional

            items_status['items'][hash_name]['curr_price'] = price
            items_status['items'][hash_name]['status'] = 3

def check(items_status):
    """
    1) If item is not yet on sale, start selling
    2) If item is on sale, set items to lowest price (but greater than the price in google docs)
    """
    price_list = None
    for hash_name in items_status['items']:

        item = items_status['items'][hash_name]
        status = item['status']
        # not sellable
        if status == 1:
            # print(f'Cant start selling {hash_name}: trade ban')
            continue
        
        platform = item['platform']
        account = item['account']
        tm_market: TmMarketApi = items_status['accounts'][account]

        if price_list is None:
            price_list = tm_market.get_item_prices(platform, 'USD', format_response=True)

        if hash_name not in price_list:
            print(f'{hash_name} not in tm market price list')
            continue
        
        sell_orders = tm_market.get_item_sell_orders(platform, hash_name)
        lowest_price = sell_orders[0]['price']
        print('hash name', hash_name, 'sell orders min sell price', sell_orders[0]['price'])
        print('hash name', hash_name, 'price list min sell price', price_list[hash_name])
        lowest_price = min(price_list[hash_name], lowest_price)
        min_sell_price = item['min_sell_price']
        print('hash name', hash_name, 'curr sell price', item['curr_price'])

        # sellable, not on sale
        if status == 2:
            if lowest_price - 1 >= min_sell_price:
                # put only 5 items on sale
                for item_id in item['item_ids_sellable'][:5]:
                    tm_market.sell_item(platform, item_id, lowest_price-1, 'USD')
                    time.sleep(1)
                print(f'Started selling {hash_name} (5x): price = {lowest_price-1}')
            else:
                print(f'Cant start selling {hash_name}: lowest price = {lowest_price}, min sell price = {min_sell_price}')
        # sellable, on sale                
        elif status == 3:
            if lowest_price < item['curr_price']:
                if lowest_price - 1 >= min_sell_price:
                    for item_id in item['item_ids_on_sale']:
                        tm_market.set_price(platform, item_id, lowest_price-1, 'USD')
                        time.sleep(1)
                    print(f'Relisted {hash_name}: curr price = {lowest_price-1}')
                else:
                    for item_id in item['item_ids_on_sale']:
                        tm_market.set_price(platform, item_id, 0, 'USD')
                        time.sleep(1)
                    print(f'Removed from the sale {hash_name}: lowest price = {lowest_price}, min sell price = {min_sell_price}')
            else:
                print(f'Do nothing with {hash_name}: its good')

def initialize():
    """
    Get items from google docs with min sell price
    """
    
    items = get_trading_items()
    if items is None:
        return 
    items = {hash_name: item for hash_name, item in items.items() if item['platform'] != 'dota2'}
    items_status = {'platforms': set(), 'items': {}, 'accounts': {}}
    for hash_name in items:
        account = items[hash_name]['account']

        items_status['items'][hash_name] = {
            'min_sell_price': items[hash_name]['sell_price'],
            'platform': items[hash_name]['platform'],
            'buy_place': items[hash_name]['buy_place'],
            'account': account,
            'item_ids_sellable': [],
            'item_ids_on_sale': [],
            'curr_price': 0,
            'status': 1
        }
        items_status['platforms'].add(items[hash_name]['platform'])

        if account not in items_status['accounts']:
            items_status['accounts'][account] = TmMarketApi(account)

    return items_status

def auto_selling():
    """
    The auto selling program assumes that 2 different accounts can't sell the same item
    (i.e. the item with the same market hash name) 
    """
    while True:
        items_status = initialize()
        if items_status is None:
            print(f'No items status. Probably the error with a googlesheet')
        else:
            refresh(items_status)
            check(items_status)
        
        time.sleep(1 * 60)

def ping(accounts: list):
    tm_markets: list[TmMarketApi] = []
    for account in accounts:
        tm_markets.append(TmMarketApi(account, refresh_access_token=True))
    
    while True:
        try:
            # this ping works on all platforms
            for tm_market in tm_markets:
                try:
                    r = tm_market.ping_new('csgo')
                    if not r['success']:
                        print(f"[{tm_market.account}] Ping failed, attempting to refresh token")
                        refresh_result = tm_market.refresh_access_token()
                        if not refresh_result:
                            print(f"[{tm_market.account}] Failed to refresh token")
                except Exception as e:
                    print(f"[{tm_market.account}] Error during ping: {str(e)}")
        except Exception as e:
            print(f"Critical error in ping thread: {str(e)}")
        
        time.sleep(2 * 60)

def trade_request(accounts: list[str], games: list[str]):
    tm_markets: list[TmMarketApi] = []
    trade_offer_managers: list[TradeOfferManager] = []
    sent_trade_offers: dict[str, bool] = {} # trade offer id -> bool
    accepted_trades: dict[str, bool] = {} # trade id -> bool

    for account in accounts:
        tm_markets.append(TmMarketApi(account, refresh_access_token=False))
        trade_offer_managers.append(TradeOfferManager(account))
    
    while True:
        for i, tm_market in enumerate(tm_markets):
            # create all trades for sold items
            for game in games:
                trades = tm_market.trade_request_give_p2p_all(game)
                print(f'[{tm_market.account}] p2p trades to create for {game} game: {trades}')

                if trades['success']:
                    for trade in trades['offers']:
                        if trade['hash'] in sent_trade_offers:
                            # trade was already sent
                            continue
                        try:
                            response = trade_offer_managers[i].send_trade_offer(
                                trade['partner'], trade['token'], trade['tradeoffermessage'], trade['items']
                            )
                        except Exception as e:
                            sent_trade_offers[trade['hash']] = True
                            continue

                        if response['success']:
                            # tm_market.trade_ready(response['offerId'])
                            sent_trade_offers[trade['hash']] = True
                            time.sleep(1)
                        else:
                            print(f'[{tm_market.account}] Failed to send trade offer, response: {response}')
            
                # accept all incoming trades
                r = tm_market.trades(game)
                print(f'[{tm_market.account}] all trades for {game} game: {r}')
                if not r['success']:
                    print(f'[{tm_market.account}] No trades to accept')
                else:
                    trades = list(filter(lambda x: x['dir'] == 'out' and x['trade_id'] != '0', r['trades']))
                    for trade in trades:
                        if trade['trade_id'] in accepted_trades:
                            # trade was already accepted
                            continue

                        try:
                            trade_offer_managers[i].accept_trade_offer(trade['trade_id'])
                            time.sleep(1)
                        except Exception as e:
                            # sometimes a guy sends several trades with same items. 
                            # after accepting one, accepting another one causes an error
                            print(f'[{tm_market.account}] Failed to accept trade with id {trade["trade_id"]}, error: {e}')
                        else:
                            print(f'[{tm_market.account}] Accepted trade: {trade}')
                        accepted_trades[trade['trade_id']] = True

        time.sleep(1 * 60)

if __name__ == "__main__":
    t1 = Thread(target=auto_selling)
    t2 = Thread(target=ping, args=[['chatthong',]])
    t3 = Thread(target=trade_request, args=[['chatthong'], ['csgo',]])
    
    t1.start()
    t2.start()
    t3.start()

    t1.join()
    t2.join()
    t3.join()
