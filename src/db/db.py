from datetime import datetime, timedelta
import psycopg2
import json
from typing import Literal, Optional
from psycopg2.errors import UniqueViolation
from threading import Semaphore
from ..config import get_config


class Database:
    def __init__(self):
        config = get_config()
        db_name = config['db']['dbname']
        user = config['db']['user']
        password = config['db']['password']
        host = config['db']['host']
        port = config['db']['port']

        # self.conn = psycopg2.connect(f"dbname={db_name} user={user} password={password}")
        self.conn = psycopg2.connect(dbname=db_name, user=user, password=password, host=host, port=port)
        self.conn.autocommit = True
        self.cur = self.conn.cursor()
        
        self._sem = Semaphore(1)
    
    def get_refresh_token(self, nickname: str):
        self.cur.execute(f'SELECT refresh_tolen FROM accounts WHERE nickname={nickname}')
        row = self.cur.fetchone()
        return row[0]

    def set_refresh_token(self, nickname: str, refresh_token: str):
        self.cur.execute(f'UPDATE accounts SET refresh_token={refresh_token} WHERE nickname={nickname}')

    @staticmethod
    def escape_hash_name(hash_name: str):
        """
        Escape characters in hash name to avoid errors
        """
        return hash_name.replace('\'', '\'\'')


    def add_new_hash_name(self, hash_name: str, escape_hash_name: bool = True):
        """
        Add new market hash name

        Params:
            `hash_name (str)`: market hash name
        """
        # if escape_hash_name:
        #     hash_name = Database.escape_hash_name(hash_name)

        try:
            query = f'INSERT INTO market_hash_names VALUES (%s)'
            self.cur.execute(query, (hash_name,))
            print(f'Added {hash_name} in market_hash_names table')
        except UniqueViolation as e:
            print(f'{hash_name} is already in market_hash_names table')

    def is_hash_name_in_table(self, hash_name: str, table_name: str, escape_hash_name: bool = False) -> bool:
        """
        Check whether the table has a row with the given hash name

        Params:
            `hash_name (str)`: hash name \n
            `table_name (str)`: name of the table \n
            `escape_hash_name (bool)`: whether to escape hash name or not
        """
        # if escape_hash_name:
        #     hash_name = Database.escape_hash_name(hash_name)

        query = f'SELECT * FROM {table_name} WHERE market_hash_name = %s'
        self.cur.execute(query, (hash_name, ))
        row = self.cur.fetchone()
        return row is not None
    
    def get_hash_names(self) -> list[str]:
        """
        Get all hash names

        Returns:
            market_hash_names (list)
        """

        self.cur.execute('SELECT * FROM market_hash_names')
        rows = self.cur.fetchall()
        hash_names = [row[0] for row in rows]
        return hash_names

    def get_hash_names_ids(self) -> dict[str, int]:
        """
        Get all hash names with their ids
        """
        self.cur.execute('SELECT * FROM market_hash_names')
        rows = self.cur.fetchall()
        return {row[0]: row[1] for row in rows}
    
    def get_hash_name_id(self, hash_name: str) -> int:
        """
        Get id of the given hash name
        """
        query = f'SELECT id FROM market_hash_names WHERE market_hash_name = %s'
        self.cur.execute(query, (hash_name,))
        row = self.cur.fetchone()
        if row is None:
            self.add_new_hash_name(hash_name)
            return self.get_hash_name_id(hash_name)
        return row[0]

    def add_tm_market_info(self, hash_name: str, daily_sell_rate: float, sell_price: int, 
                           last_updated: int, url: str, escape_hash_name: bool = True,
                           sell_history: list = [], discount: int = -1):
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
        # if escape_hash_name:
        #     hash_name = Database.escape_hash_name(hash_name)

        # if sell_history is None:
        #     sell_history = '\{\}'
        # else:
        #     sell_history = json.dumps(sell_history)
        sell_history_str = json.dumps(sell_history)

        hash_name_id = self.get_hash_name_id(hash_name)
        if self.is_hash_name_in_table(hash_name, 'tm_market'):
            query = f'UPDATE tm_market \
                    SET sell_history = %s, \
                    last_updated = %s, \
                    sell_rate = %s, \
                    sell_price = %s, \
                    url = %s, \
                    discount = %s \
                    WHERE market_hash_name_id = %s \
                    '
            self.cur.execute(query, (sell_history_str, last_updated, daily_sell_rate, sell_price, url, discount, hash_name_id))
        else:
            query = f'INSERT INTO tm_market(market_hash_name, sell_history, last_updated, sell_rate, sell_price, url, discount, market_hash_name_id) \
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)'
            self.cur.execute(query, (hash_name, sell_history_str, last_updated, daily_sell_rate, sell_price, url, discount, hash_name_id))
    
    def add_tm_market_supply_info(self, hash_name: str, supply_24h: int, supply_72h: int, supply_7d: int, 
                                  dates_24h: str, dates_72h: str, dates_7d: str, 
                                  supply_count_inaccuracy: bool):
        # hash_name = Database.escape_hash_name(hash_name)
        # dates_24h = Database.escape_hash_name(dates_24h)
        # dates_72h = Database.escape_hash_name(dates_72h)
        # dates_7d = Database.escape_hash_name(dates_7d)

        if not self.is_hash_name_in_table(hash_name, 'tm_market'):
            self.add_new_hash_name(hash_name, False)
            self.add_tm_market_info(hash_name, 0.0, -1, -1, '', escape_hash_name=False)

        query = f'UPDATE tm_market \
                SET supply_24h = %s,\
                supply_72h = %s,\
                supply_7d = %s,\
                dates_24h = %s,\
                dates_72h = %s,\
                dates_7d = %s, \
                supply_count_inaccuracy = %s \
                WHERE market_hash_name = %s'
        self.cur.execute(
                query, (supply_24h, supply_72h, supply_7d, dates_24h, dates_72h, dates_7d, supply_count_inaccuracy, hash_name)
        )

    def add_tm_market_full_sale_history(self, hash_name: str, sales: list, ts: int):
        # hash_name = Database.escape_hash_name(hash_name)
        hash_name_id = self.get_hash_name_id(hash_name)
        sales_str = json.dumps(sales)

        if not self.is_hash_name_in_table(hash_name, 'tm_market_full_sale_history'):
            query = f'INSERT INTO tm_market_full_sale_history(market_hash_name, market_hash_name_id, full_history, ts) \
                      VALUES (%s, %s, %s, %s)'
            self.cur.execute(
                query, (hash_name, hash_name_id, sales_str, ts)
            )
        else:
            query = f'UPDATE tm_market_full_sale_history \
                    full_history = %s, \
                    ts = %s \
                    WHERE market_hash_name_id = %s \
                    '
            self.cur.execute(
                query, (sales_str, ts, hash_name_id)
            )

    def get_tm_market_full_sale_history(self, hash_name: str):
        hash_name_id = self.get_hash_name_id(hash_name)
        query = 'SELECT full_histroy from tm_marekt_full_sale_history WHERE market_hash_name_id = %s'
        self.cur.execute(query, (hash_name_id, ))
        row = self.cur.fetchone()
        if row is None:
            raise Exception(f'No full sale history was found in db for {hash_name}')
        return row[0]

    def get_steam_market_last_updated(self) -> datetime:
        query = 'SELECT last_updated FROM steam_market ORDER BY last_updated DESC LIMIT 1'
        self.cur.execute(query, )
        row = self.cur.fetchone()
        if row is None:
            print('couldnt get last updated timestamp from steam market table...')
            return datetime.fromtimestamp(0)
        return datetime.fromtimestamp(row[0])

    def add_steam_market_info(self, hash_name: str, 
                              last_week_avg_price: int, last_week_sale_amount: int, last_week_price_change: float,
                              last_month_avg_price: int, last_month_sale_amount: int, last_month_price_change: float,
                              url: str, last_updated: int, sell_history: list):
        """
        Add (or update) steam market info to db

        Params:
            `hash_name (str)`: market hash name \n
            `last_week_avg_price (int)`: last week average price \n
            `last_week_sale_amount (int)`: last week sale amount \n
            `url (str)`: url to the item \n
            `last_updated (int)`: timestamp \n
            `sell_history (dict)`: history of sales \n
            `last_week_price_change (float)`: last week price change in percentages\n
        """
        # hash_name = Database.escape_hash_name(hash_name)
        # sell_history = Database.escape_hash_name(json.dumps(sell_history))

        sell_history_str = json.dumps(sell_history)

        with self._sem:
            if self.is_hash_name_in_table(hash_name, 'steam_market'):
                query = f'UPDATE steam_market \
                        SET last_week_avg_price = %s, \
                        last_week_sale_amount = %s, \
                        last_week_price_change = %s, \
                        last_month_avg_price = %s, \
                        last_month_sale_amount = %s, \
                        last_month_price_change = %s, \
                        url = %s, \
                        last_updated = %s, \
                        sell_history = %s \
                        WHERE market_hash_name = %s \
                        '
                self.cur.execute(
                    query, (last_week_avg_price, last_week_sale_amount, last_week_price_change, last_month_avg_price, 
                    last_month_sale_amount, last_month_price_change, url, last_updated, sell_history_str, hash_name)
                )
            else:
                hash_name_id = self.get_hash_name_id(hash_name)
                query = f'INSERT INTO steam_market( \
                        market_hash_name, \
                        last_week_avg_price, last_week_sale_amount, last_week_price_change, \
                        last_month_avg_price, last_month_sale_amount, last_month_price_change, \
                        url, last_updated, sell_history, market_hash_name_id ) \
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)'
                self.cur.execute(
                    query,
                    (hash_name, last_week_avg_price, last_week_sale_amount, last_week_price_change,
                     last_month_avg_price, last_month_sale_amount, last_month_price_change,
                     url, last_updated, sell_history_str, hash_name_id)
                )
        
    def get_steam_market_info(self, hash_name: str, use_semaphor: bool = True):
        """
        Get steam market info

        Params:
            `hash_name (str)`: market hash name
        
        Returns:
            `row (tuple)`: row from steam market table
        """
        # hash_name = Database.escape_hash_name(hash_name)

        def _get_row():
            query = f'SELECT * FROM steam_market WHERE market_hash_name = %s'
            self.cur.execute(
                query, (hash_name, )
            )
            row = self.cur.fetchone()
            return row

        if use_semaphor:
            with self._sem:
                row = _get_row()
        else:
            row = _get_row()
        return row

    def get_steam_sell_history(self, hash_name: str):
        """
        Get steam market info

        Params:
            `hash_name (str)`: market hash name
        
        Returns:
            `sell_history (dict)`: sell history of steam
        """
        with self._sem:
            steam_market_info = self.get_steam_market_info(hash_name, False)
            if steam_market_info is not None:
                return steam_market_info[5]
            else:
                return None
        # steam_market_info = self.get_steam_market_info(hash_name)
        # if steam_market_info is not None:
        #     return steam_market_info[5]
        # else:
        #     return None
        
    def get_steam_last_week_avg_price(self, hash_name: str):
        """
        Get steam market info

        Params:
            `hash_name (str)`: market hash name
        
        Returns:
            `sell_history (dict)`: sell history of steam
        """
        with self._sem:
            steam_market_info = self.get_steam_market_info(hash_name, False)
            if steam_market_info is not None:
                return steam_market_info[1]
            else:
                return None

    def get_tm_market_info(self, hash_name: str):
        """
        Get tm makret info for given hash name

        Params:
            `hash_name (str)`: hash name of the skin
        """
        # hash_name = Database.escape_hash_name(hash_name)

        with self._sem:
            query = f'SELECT * FROM tm_market WHERE market_hash_name = %s'
            self.cur.execute(
                query, (hash_name, )
            )
            row = self.cur.fetchone()
            return row


    def add_tm_market_sell_orders(self, hash_name: str, sell_orders: dict, ts: int):
        """
        Add (or update) a sell order for the item on tm market

        Params:
            `hash_name (str)`: market hash name \n
            `sell_orders (dict)`: json object of sell orders \n
            `ts (int)`: timestamp when the data was collected
        """
        # hash_name = Database.escape_hash_name(hash_name)
        hash_name_id = self.get_hash_name_id(hash_name)

        sell_orders_str = json.dumps(sell_orders)
        
        query = f'INSERT INTO tm_market_sell_orders(market_hash_name, sell_order, ts, market_hash_name_id) \
                  VALUES (%s, %s, %s, %s)'
        self.cur.execute(
            query, (hash_name, sell_orders_str, ts, hash_name_id,)
        )
    
    def get_tm_sell_orders(self, hash_name: str, count: int = 0, 
                           start_ts: Optional[int] = None, end_ts: Optional[int] = None):
        """
        Get all sell orders for given hash name

        Params:
            `hash_name (str)`: hash name of the skin
        """
        # hash_name = Database.escape_hash_name(hash_name)
        hash_name_id = self.get_hash_name_id(hash_name)
        
        query = f'SELECT sell_orders_id, ts FROM tm_market_sell_orders WHERE market_hash_name_id = {hash_name_id}'
        # query = f'SELECT sell_order, ts FROM tm_market_sell_orders WHERE market_hash_name = \'{hash_name}\''
        if start_ts is not None:
            query += f' AND ts >= {start_ts}'
        if end_ts is not None:
            query += f' AND ts <= {end_ts}'

        query += f' ORDER BY ts desc LIMIT {count}'
        with self._sem:
            self.cur.execute(query)
            rows = self.cur.fetchall()

        sell_orders = [{"sell_orders_id": row[0], "ts": row[1]} for row in rows]
        return sell_orders

    def get_all_tm_sell_orders(self, start_ts: Optional[int] = None, end_ts: Optional[int] = None) -> dict:
        """
        Get all tm sell orders ids for all items

        Returns:
            `sell_orders_dict (dict)`: dictionary of sell orders ids for all items
        """

        curr_date = datetime.now()
        week_ago_date = curr_date - timedelta(days=8)
        week_ago_ts = int(week_ago_date.timestamp())
        query = f'SELECT market_hash_name, sell_orders_id, ts FROM tm_market_sell_orders'
        if start_ts is None and end_ts is None:
            query += f' WHERE ts >= {week_ago_ts}'
        elif start_ts is not None and end_ts is None:
            query += f' WHERE ts >= {start_ts}'
        elif start_ts is None and end_ts is not None:
            query += f' WHERE ts <= {end_ts}'
        else:
            query += f' WHERE ts >= {start_ts} AND ts <= {end_ts}'

        query += ' ORDER BY ts desc'

        self.cur.execute(query)
        rows = self.cur.fetchall()
        sell_orders_dict = {}
        for row in rows:
            market_hash_name = row[0]
            sell_orders_id = row[1]
            ts = row[2]

            if sell_orders_dict.get(market_hash_name):
                sell_orders_dict[market_hash_name]['sell_orders_ids'].append(sell_orders_id)
                sell_orders_dict[market_hash_name]['ts'].append(ts)
            else:
                sell_orders_dict[market_hash_name] = {
                        'sell_orders_ids': [sell_orders_id],
                        'ts': [ts]
                }
        return sell_orders_dict
    
    def get_tm_sell_orders_by_ids(self, sell_orders_ids: list[int]) -> list[int]:
        """
        Get all sell orders ids for given hash name
        """
        self.cur.execute(
            f'SELECT sell_order FROM tm_market_sell_orders WHERE sell_orders_id IN ({", ".join(map(str, sell_orders_ids))}) ORDER BY ts desc'
        )
        rows = self.cur.fetchall()
        return [row[0] for row in rows]
        
    
    def get_tm_avg_price(self, hash_name: str) -> int:
        """
        Get last week avg sell price

        Params: 
            `hash_name (str)`: hash name of the skin
        """
        # hash_name = Database.escape_hash_name(hash_name)

        query = f'SELECT sell_price FROM tm_market WHERE market_hash_name = %s'
        self.cur.execute(
            query, (hash_name, )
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
        # hash_name = Database.escape_hash_name(hash_name)

        with self._sem:
            query = f'SELECT sell_rate FROM tm_market WHERE market_hash_name = %s'
            self.cur.execute(
                query, (hash_name, )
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
        # hash_name = Database.escape_hash_name(hash_name)

        query = f'SELECT discount FROM tm_market WHERE market_hash_name = %s'
        self.cur.execute(
            query, (hash_name,)
        )
        row = self.cur.fetchone()
        if row is None:
            return 0
        return row[0]

    def get_tm_sell_history(self, hash_name: str):
        """
        Get sale history for given hash name

        Params:
            `hash_name (str)`: hash name of the skin
        """
        # hash_name = Database.escape_hash_name(hash_name)

        with self._sem:
            query = f'SELECT sell_history FROM tm_market WHERE market_hash_name = %s'
            self.cur.execute(
                query, (hash_name,)
            )
            row = self.cur.fetchone()

            return row[0] if row is not None else []

    def get_items(self, type_: Literal['falling', 'raising', 'all']) -> dict[str, dict]:
        """
        Get items that are falling or raising in price last week on steam
        """

        if type_ == 'falling':
            comparison_str = '<= 0'
        elif type_ == 'raising':
            comparison_str = '> 0'
        elif type_ == 'all':
            comparison_str = ''
        else:
            raise ValueError(f'type_ argument can accept only 3 values: "falling", "raising", "all". Got value "{type_}"')

        query = f'SELECT steam_market.market_hash_name, steam_market.url, \
                steam_market.last_week_avg_price, steam_market.last_week_sale_amount, steam_market.last_week_price_change, \
                steam_market.last_month_avg_price, steam_market.last_month_sale_amount, steam_market.last_month_price_change, \
                tm_market.url, tm_market.sell_rate, \
                tm_market.supply_24h, tm_market.supply_72h, tm_market.supply_7d, \
                tm_market.dates_24h, tm_market.dates_72h, tm_market.dates_7d, \
                tm_market.supply_count_inaccuracy, tm_market.last_updated \
                FROM steam_market \
                INNER JOIN tm_market ON steam_market.market_hash_name = tm_market.market_hash_name'
        if type_ != 'all':
            query += f' WHERE steam_market.last_week_price_change {comparison_str}'
        query += ' ORDER BY tm_market.last_updated desc'

        self.cur.execute(query)   
        
        rows = self.cur.fetchall()
        items = []
        items = {}
        for row in rows:
            hash_name = row[0]
            if not items.get(hash_name):
                items[hash_name] = {}
                items[hash_name]['market_hash_name'] = row[0]
                items[hash_name]['steam_market_url'] = row[1] 

                items[hash_name]['steam_market_last_week_avg_price'] = row[2]
                items[hash_name]['steam_market_last_week_sale_amount'] = row[3]
                items[hash_name]['steam_market_last_week_price_change'] = row[4]

                items[hash_name]['steam_market_last_month_avg_price'] = row[5]
                items[hash_name]['steam_market_last_month_sale_amount'] = row[6]
                items[hash_name]['steam_market_last_month_price_change'] = row[7]

                items[hash_name]['tm_market_url'] = row[8]

                items[hash_name]['tm_market_daily_sale_rate'] = row[9]

                items[hash_name]['tm_market_supply_24h'] = row[10]
                items[hash_name]['tm_market_supply_72h'] = row[11]
                items[hash_name]['tm_market_supply_7d'] = row[12]

                items[hash_name]['tm_market_dates_24h'] = row[13]
                items[hash_name]['tm_market_dates_72h'] = row[14]
                items[hash_name]['tm_market_dates_7d'] = row[15]

                items[hash_name]['tm_market_supply_count_inaccuracy'] = row[16]

                items[hash_name]['tm_market_last_updated'] = row[17]

                # items[hash_name]['tm_market_sell_orders'] = [row[17]]
            else:
                pass
                # items[hash_name]['tm_market_sell_orders'].append(row[17])
        return items
