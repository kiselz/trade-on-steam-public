import psycopg2
import json
from psycopg2.errors import UniqueViolation, InFailedSqlTransaction


class Database:
    def __init__(self):
        self.conn = psycopg2.connect("dbname = items_csgo user=postgres password=313nnbbbb")
        self.conn.autocommit = True
        self.cur = self.conn.cursor()
    
    @staticmethod
    def escape_hash_name(hash_name: str):
        """
        Escape characters in hash name to avoid errors
        """
        return hash_name.replace('\'', '\'\'')

    def add_new_hash_name(self, hash_name: str):
        """
        Add new market hash name

        Params:
            `hash_name (str)`: market hash name
        """
        hash_name = Database.escape_hash_name(hash_name)

        try:
            self.cur.execute(
                f'INSERT INTO market_hash_names VALUES (\'{hash_name}\')'
            )
            print(f'Added {hash_name} in db')
        except UniqueViolation as e:
            print(f'{hash_name} is already in db')

    def is_hash_name_in_table(self, hash_name: str, table_name: str, escape_hash_name: bool = False) -> bool:
        """
        Check whether the table has a row with the given hash name

        Params:
            `hash_name (str)`: hash name \n
            `table_name (str)`: name of the table \n
            `escape_hash_name (bool)`: whether to escape hash name or not
        """
        if escape_hash_name:
            hash_name = Database.escape_hash_name(hash_name)

        self.cur.execute(
            f'SELECT * FROM {table_name} WHERE market_hash_name = \'{hash_name}\''
        )
        row = self.cur.fetchone()
        return row is not None
    
    def get_hash_names(self) -> list:
        """
        Get all hash names

        Returns:
            market_hash_names (list)
        """

        self.cur.execute('SELECT * FROM market_hash_names')
        rows = self.cur.fetchall()
        hash_names = [row[0] for row in rows]
        return hash_names

    def add_tm_market_info(self, hash_name: str, daily_sell_rate: float, sell_price: int, 
                           last_updated: int, url: str, sell_history: dict = None, discount: int = None):
        """
        Add (or update) tm market info

        Params:
            `hash_name (str)`: market hash name \n
            `daily_sell_rate (float)`: rough daily sale rate of the item \n
            `sell_price (int)`: average sell price (in KOPECKS) \n
            `last_updated (int)`: timestamp when the info was collected \n
            `url (str)`: url to the item \n
            `sell_history (dict)`: json object of sell history \n
            `discount (int)`: item's discount
        """
        hash_name = Database.escape_hash_name(hash_name)

        if sell_history is None:
            sell_history = '\{\}'
        else:
            sell_history = json.dumps(sell_history)

        if self.is_hash_name_in_table(hash_name, 'tm_market'):
            self.cur.execute(
                f'UPDATE tm_market \
                SET sell_history = \'{sell_history}\', \
                last_updated = {last_updated}, \
                sell_rate = {daily_sell_rate}, \
                sell_price = {sell_price}, \
                url = \'{url}\', \
                discount = \'{discount}\' \
                WHERE market_hash_name = \'{hash_name}\' \
                '
            )
        else:
            self.cur.execute(
                f'INSERT INTO tm_market(market_hash_name, sell_history, last_updated, sell_rate, sell_price, url, discount) \
                VALUES (\'{hash_name}\', \'{sell_history}\', {last_updated}, {daily_sell_rate}, {sell_price}, \'{url}\', {discount})'
            )
    
    def add_steam_market_info(self, hash_name: str, last_week_avg_price: int, last_week_sale_amount: int,
                              url: str, last_updated: int, sell_history: dict):
        """
        Add (or update) steam market info to db

        Params:
            `hash_name (str)`: market hash name \n
            `last_week_avg_price (int)`: last week average price \n
            `last_week_sale_amount (int)`: last week sale amount \n
            `url (str)`: url to the item \n
            `last_updated (int)`: timestamp \n
            `sell_history (dict)`: history of sales \n
        """
        hash_name = Database.escape_hash_name(hash_name)
        sell_history = Database.escape_hash_name(json.dumps(sell_history))

        if self.is_hash_name_in_table(hash_name, 'steam_market'):
            self.cur.execute(
                f'UPDATE steam_market \
                SET last_week_avg_price = {last_week_avg_price}, \
                last_week_sale_amount = {last_week_sale_amount}, \
                url = \'{url}\', \
                last_updated = {last_updated}, \
                sell_history = \'{sell_history}\' \
                WHERE market_hash_name = \'{hash_name}\' \
                '
            )
        else:
            self.cur.execute(
                f'INSERT INTO steam_market( \
                market_hash_name, last_week_avg_price, last_week_sale_amount, url, last_updated, sell_history) \
                VALUES (\'{hash_name}\', {last_week_avg_price}, {last_week_sale_amount}, \'{url}\', {last_updated}, \'{sell_history}\')'
            )
        
    def get_steam_market_info(self, hash_name: str):
        """
        Get steam market info

        Params:
            `hash_name (str)`: market hash name
        
        Returns:
            `row (tuple)`: row from steam market table
        """
        hash_name = Database.escape_hash_name(hash_name)

        self.cur.execute(
            f'SELECT * FROM steam_market WHERE market_hash_name = \'{hash_name}\''
        )
        row = self.cur.fetchone()
        return row
    
    def get_steam_sell_history(self, hash_name: str):
        """
        Get steam market info

        Params:
            `hash_name (str)`: market hash name
        
        Returns:
            `sell_history (dict)`: sell history of steam
        """
        steam_market_info = self.get_steam_market_info(hash_name)
        if steam_market_info is not None:
            return steam_market_info[5]
        else:
            return None
        
    def get_steam_last_week_avg_price(self, hash_name: str):
        """
        Get steam market info

        Params:
            `hash_name (str)`: market hash name
        
        Returns:
            `sell_history (dict)`: sell history of steam
        """
        steam_market_info = self.get_steam_market_info(hash_name)
        if steam_market_info is not None:
            return steam_market_info[1]
        else:
            return None

    def add_tm_market_sell_orders(self, hash_name: str, sell_orders: dict, ts: int):
        """
        Add (or update) a sell order for the item on tm market

        Params:
            `hash_name (str)`: market hash name \n
            `sell_orders (dict)`: json object of sell orders \n
            `ts (int)`: timestamp when the data was collected
        """
        hash_name = Database.escape_hash_name(hash_name)

        sell_orders = json.dumps(sell_orders)
        
        self.cur.execute(
            f'INSERT INTO tm_market_sell_orders(market_hash_name, sell_order, ts) \
            VALUES (\'{hash_name}\', \'{sell_orders}\', {ts})'
        )
    
    def get_tm_sell_orders(self, hash_name: str) -> dict:
        """
        Get all sell orders for given hash name

        Params:
            `hash_name (str)`: hash name of the skin
        """
        hash_name = Database.escape_hash_name(hash_name)
        
        self.cur.execute(
            f'SELECT sell_order, ts FROM tm_market_sell_orders WHERE market_hash_name = \'{hash_name}\' \
              ORDER BY ts asc'
        )
        rows = self.cur.fetchall()
        sell_orders = [{"sell_orders": row[0], "ts": row[1]} for row in rows]
        return sell_orders
    
    def get_tm_avg_price(self, hash_name: str) -> int:
        """
        Get last week avg sell price

        Params: 
            `hash_name (str)`: hash name of the skin
        """
        hash_name = Database.escape_hash_name(hash_name)

        self.cur.execute(
            f'SELECT sell_price FROM tm_market WHERE market_hash_name = \'{hash_name}\''
        )
        row = self.cur.fetchone()
        if row is None:
            return 0
        
        return row[0]

    def get_tm_last_week_daily_sale_rate(self, hash_name: str) -> int:
        """
        Get last week daily sale rate

        Params: 
            `hash_name (str)`: hash name of the skin
        """
        hash_name = Database.escape_hash_name(hash_name)

        self.cur.execute(
            f'SELECT sell_rate FROM tm_market WHERE market_hash_name = \'{hash_name}\''
        )
        row = self.cur.fetchone()
        if row is None:
            return 0
        
        return row[0]

    def get_tm_discount(self, hash_name: str) -> int:
        """
        Get item's discount 

        Params: 
            `hash_name (str)`: hash name of the skin
        """
        hash_name = Database.escape_hash_name(hash_name)

        self.cur.execute(
            f'SELECT discount FROM tm_market WHERE market_hash_name = \'{hash_name}\''
        )
        row = self.cur.fetchone()
        if row is None:
            return 0
        
        return row[0]   
    def get_tm_sell_history(self, hash_name: str) -> dict:
        """
        Get sale history for given hash name

        Params:
            `hash_name (str)`: hash name of the skin
        """
        hash_name = Database.escape_hash_name(hash_name)

        self.cur.execute(
            f'SELECT sell_history FROM tm_market WHERE market_hash_name = \'{hash_name}\''
        )
        row = self.cur.fetchone()

        return row[0] if row is not None else []