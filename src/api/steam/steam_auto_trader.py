from .steam_api import SteamApi
from .enums import AppIds, Currency
import time


class SteamAutoTrader:
    """
    1st step: setting new buy orders 
    iterate through a given list of items. 
    if i have already a sell listing for this item, skip it
    if it's profitable, then create a new buy order

    2nd step: setting new sell orders
    check buy orders status
    if it was successfully acomplished, list it on a sale

    3rd step: refresh already setted orders
    if it's a buy order check that a price is highest among others and still profitable
    the same with a sell order, but the price should be cheapest
    """

    # 100 kopecks
    MIN_TRADE_PROFIT = 100
    
    # how much (maximum) does it take for confirmator to create a new listing
    CONFIRMATOR_CHECK_PAUSE_SEC = 60

    def __init__(self, steam_nickname: str):
        self.steam = SteamApi(steam_nickname)
        # id -> {'hash_name': '...', 'id': ..., 'type': sell/buy, 'quantity': 1, 'price': ... }
        self.setted_orders = {} 
        self.items_to_trade = []

    def start_trading_specific_items(self, items: list):
        self.items_to_trade = items

        while True:
            self._refresh_orders()
            self._set_new_buy_orders()
            self._set_new_sell_orders()

            print('sleeping for 3 minutes')
            time.sleep(3 * 60)

    def _set_new_buy_orders(self):
        balance = self.steam.get_balance()

        sell_listings = self.steam.get_my_sell_listings()
        sell_listing_hash_names = list(map(lambda listing: listing['hash_name'], sell_listings))
        for item in self.items_to_trade:
            item_nameid = item['item_nameid']
            hash_name = item['hash_name']
            app_id = item['app_id']
            context_id = item['context_id']
            min_trade_profit = item.get('min_trade_profit', SteamAutoTrader.MIN_TRADE_PROFIT)

            setted_order_hash_names = list(map(lambda order: order['hash_name'], self.setted_orders.values()))
            if hash_name in setted_order_hash_names:
                continue

            if hash_name in sell_listing_hash_names:
                continue

            orders_histogram = self.steam.get_item_orders_histogram('RU', 'english', Currency.RUB, item_nameid, AppIds(app_id), hash_name) 
            max_buy_order_price = int(orders_histogram['highest_buy_order']) + 1
            min_sell_order_price = SteamApi.get_seller_receive_price(int(orders_histogram['lowest_sell_order']))

            if max_buy_order_price > balance:
                print(f'cant set a buy order for {hash_name} for {max_buy_order_price}, my current balance is {balance}')
                continue

            if min_sell_order_price - max_buy_order_price >= min_trade_profit:
                r = self.steam.create_buy_order(AppIds(app_id), hash_name, Currency.RUB, max_buy_order_price, 1)
                if r['success'] == 1:
                    print(f'Created a new buy order for {hash_name}: 1x - {max_buy_order_price + 1}')
                    id_ = r['buy_orderid']
                    self.setted_orders[id_] = {
                        'hash_name': hash_name,
                        'id': id_,
                        'item_nameid': item_nameid,
                        'app_id': app_id,
                        'context_id': context_id,
                        'type': 'buy',
                        'quantity': 1,
                        'price': max_buy_order_price,
                        'min_trade_profit': min_trade_profit,
                    }
                else:
                    print(f'couldnt create a new buy order for {hash_name}. Response: {r}')

    def _set_new_sell_orders(self):
        current_buy_orders = self.steam.get_my_buy_orders()
        current_buy_order_ids = list(map(lambda order: order['id'], current_buy_orders))

        setted_buy_orders = list(filter(lambda order: order['type'] == 'buy', self.setted_orders.values()))
        setted_buy_order_ids = list(map(lambda order: order['id'], setted_buy_orders))

        executed_order_ids = []
        for order_id in setted_buy_order_ids:
            if order_id not in current_buy_order_ids:
                executed_order_ids.append(order_id)
        
        inventories = {}
        buy_prices = {}
        for order_id in executed_order_ids:
            order_info = self.setted_orders[order_id]
            app_id = order_info['app_id']
            context_id = order_info['context_id']
            hash_name = order_info['hash_name']
            item_nameid = order_info['item_nameid']
            buy_price = order_info['price']
            min_trade_profit = order_info['min_trade_profit']

            orders_histogram = self.steam.get_item_orders_histogram('RU', 'english', Currency.RUB, item_nameid, AppIds(app_id), hash_name) 
            min_sell_order_price = int(orders_histogram['lowest_sell_order'])
            my_sell_price = SteamApi.get_seller_receive_price(min_sell_order_price - 1)

            if inventories.get(app_id) is None:
                inventories[app_id] = {context_id: self.steam.get_user_inventory(app_id, context_id)}

            asset_ids = inventories[app_id][context_id][hash_name]['ids']
            # i assume i always create a buy order for exact 1 item
            asset_id_to_sell = asset_ids[0]

            if min_sell_order_price - buy_price >= min_trade_profit:
                r = self.steam.sell_item(app_id, context_id, asset_id_to_sell, 1, my_sell_price)
                if r['success']:
                    print(f'Created a new sell order for {hash_name}: selling price with fees = {my_sell_price}, buy price = {buy_price}')
                    buy_prices[hash_name] = buy_price
                else:
                    print(f'couldnt create a new sell order for {hash_name}. Reponse: {r}')

        # deleting executed orders
        for order_id in executed_order_ids:
            del self.setted_orders[order_id]

        # make sure that a confirmator creates a sell listing
        if len(executed_order_ids) > 0:
            print(f'sleeping for {SteamAutoTrader.CONFIRMATOR_CHECK_PAUSE_SEC} seconds')
            time.sleep(SteamAutoTrader.CONFIRMATOR_CHECK_PAUSE_SEC)

        # add a newly created sell listing to a self.setted_orders
        sell_listings = self.steam.get_my_sell_listings()
        sell_listings = list(filter(lambda listing: listing['hash_name'] in buy_prices, sell_listings))
        for sell_listing in sell_listings:
            id_ = sell_listing['id']
            item_info = list(filter(lambda entry: entry['hash_name'] == sell_listing['hash_name'], self.items_to_trade))
            if len(item_info) == 0:
                continue

            item_info = item_info[0]
            min_trade_profit = item_info.get('min_trade_profit', SteamAutoTrader.MIN_TRADE_PROFIT)
            self.setted_orders[id_] = {
                'hash_name': sell_listing['hash_name'],
                'id': id_,
                'item_nameid': item_info['item_nameid'],
                'app_id': item_info['app_id'],
                'context_id': item_info['context_id'],
                'type': 'sell',
                'quantity': 1,
                'price': sell_listing['price'],
                'buy_price': buy_prices[sell_listing['hash_name']],
                'min_trade_profit': min_trade_profit,
            }


    def _refresh_orders(self):
        """
        Refresh already set orders \n
        Set highest price for buy orders and lowest for sell orders
        """

        deleted_order_ids = []
        for order_id, order_info in self.setted_orders.items():
            app_id = order_info['app_id']
            context_id = order_info['context_id']
            hash_name = order_info['hash_name']
            item_nameid = order_info['item_nameid']
            price = order_info['price']
            min_trade_profit = order_info['min_trade_profit']
            type_ = order_info['type']
            
            orders_histogram = self.steam.get_item_orders_histogram('RU', 'english', Currency.RUB, item_nameid, AppIds(app_id), hash_name) 
            max_buy_order_price = int(orders_histogram['highest_buy_order']) 
            min_sell_order_price = int(orders_histogram['lowest_sell_order'])
            min_sell_order_price_with_fees = SteamApi.get_seller_receive_price(min_sell_order_price)
            my_sell_order_price = min_sell_order_price - 1
            my_sell_order_price_with_fees = SteamApi.get_seller_receive_price(my_sell_order_price)

            if type_ == 'buy':
                if max_buy_order_price == price:
                    print(f'dont do anything with {hash_name}: its good')
                elif max_buy_order_price > price:
                    profit = min_sell_order_price_with_fees - (max_buy_order_price + 1) 
                    if profit >= min_trade_profit:
                        r = self.steam.cancel_buy_order(app_id, hash_name, order_id)
                        order_info['new_buy_price'] = max_buy_order_price + 1
                        deleted_order_ids.append(order_id)
                    else:
                        print(f'cant relist {hash_name}, current profit: {profit}')
                        # TODO: decide whether to cancel a buy order in that case?
                else:
                    print(f'{hash_name} wtf with buy order, my order is not highest according to steam')
            elif type_ == 'sell':
                buy_price = order_info['buy_price']
                if min_sell_order_price == price:
                    print(f'do nothing with {hash_name}: its good')
                elif min_sell_order_price < price:
                    profit = min_sell_order_price_with_fees - buy_price
                    if profit >= min_trade_profit:
                        r = self.steam.remove_listing(order_id)
                        inventory = self.steam.get_user_inventory(app_id, context_id)
                        asset_id = inventory[hash_name]['ids'][0]
                        r = self.steam.sell_item(app_id, context_id, asset_id, 1, my_sell_order_price_with_fees)
                        print(f'relisted sell order for {hash_name}: new price: {max_buy_order_price+1}')
                        deleted_order_ids.append(order_id)
                    else:
                        print(f'cant relist {hash_name}: min profit = {min_trade_profit}, current profit: {profit}')
                else:
                    print(f'{hash_name} wtf wit sell order, my order is not lowest according to steam')
            else:
                raise Exception('wrong order type')

        
        deleted_sell_orders = list(filter(lambda order_id: self.setted_orders[order_id]['type'] == 'sell', deleted_order_ids))
        if len(deleted_sell_orders) > 0:
            # make sure that a confirmator creates a sell listing
            print(f'sleeping for {SteamAutoTrader.CONFIRMATOR_CHECK_PAUSE_SEC}')
            time.sleep(SteamAutoTrader.CONFIRMATOR_CHECK_PAUSE_SEC)


        sell_listings = self.steam.get_my_sell_listings()
        for order_id in deleted_order_ids:
            order_info = self.setted_orders[order_id]
            hash_name = order_info['hash_name']
            app_id = order_info['app_id']
            if order_info['type'] == 'sell':
                new_sell_listing = list(filter(lambda listing: listing['hash_name'] == order_info['hash_name'], sell_listings))[0]
                new_price = new_sell_listing['price']
                new_id = new_sell_listing['id']
                self.setted_orders[new_id] = {**order_info}
                self.setted_orders[new_id]['id'] = new_id
                self.setted_orders[new_id]['price'] = new_price 
            elif order_info['type'] == 'buy':
                new_buy_price = order_info['new_buy_price']
                r = self.steam.create_buy_order(AppIds(app_id), hash_name, Currency.RUB, new_buy_price, 1)
                id_ = r['buy_orderid']
                self.setted_orders[id_] = {**order_info}
                self.setted_orders[id_]['id'] = id_
                self.setted_orders[id_]['price'] = new_buy_price
                print(f'relisted buy order for {hash_name}: new price: {new_buy_price}')
 
            del self.setted_orders[order_id]
