import httpx
import time

from pydantic import functional_serializers
from .response_models import *
from datetime import datetime
from ...config import get_config


BASE_URL = 'https://buff.163.com/'
BASE_API_URL = f'{BASE_URL}api/'


class Buff163:
    def __init__(self):
        config = get_config()
        cookies = config['buff163']['cookies']
        cookies_dict = {}

        # cookies are required to get goods from 2nd and further pages
        for cookie in cookies.split('; '):
            cookie_name, cookie_value = cookie.split('=')
            cookies_dict[cookie_name] = cookie_value

        headers = {
            'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36'
        }

        self.client = httpx.Client(headers=headers, cookies=cookies_dict)

        debug_enabled = {
            'proxies': {
                "http://": "http://127.0.0.1:8080",
                "https://": "https://127.0.0.1:8080",
            },
            'verify': False,
        }
        # enable debug here
        self.client = httpx.Client(headers=headers, cookies=cookies_dict, **debug_enabled)

    def make_request(self, get_json: bool = True, add_timestamp: bool = True, **kwargs):
        while True:

            # add timestamp to params
            if add_timestamp:
                now_dt = datetime.now()
                now_ts = int(now_dt.timestamp())
                params = kwargs.get('params', {})
                params['_'] = now_ts
                kwargs['params'] = params

            r = self.client.request(**kwargs)

            if r.status_code == 429:
                time.sleep(10)
                continue

            if get_json:
                return r.json()
            else:
                return r.text

    def get_items_on_sale(self, game: SupportedGamesType, page_num: int = 1) -> GoodsResponse:
        url = f'{BASE_API_URL}market/goods'

        params = {
            'game': game,
            'page_num': page_num,
            'tab': 'selling'
        }

        r = self.make_request(url=url, method='get', params=params)
        model = GoodsResponse(**r)
        return model

    def get_item_sell_orders(self, game: SupportedGamesType, goods_id: str, page_num: int = 1, 
                             allow_tradable_cooldown: bool = True) -> SellOrdersResponse:
        url = f'{BASE_API_URL}market/goods/sell_order'

        params = {
            'game': game,
            'goods_id': goods_id,
            'page_num': page_num,
            'sort_by': 'default',
            'mode': '',
            'allow_tradable_cooldown': int(allow_tradable_cooldown),
        }
        r = self.make_request(url=url, method='get', params=params)
        model = SellOrdersResponse(**r)
        return model

    def get_price_history(self, game: SupportedGamesType, goods_id: str, days: PriceHistoryDays, 
                          type_: PriceHistoryType, currency: PriceHistoryCurrency) -> PriceHistoryResponse:
        url = f'{BASE_API_URL}market/goods/price_history/buff'

        params = {
            'game': game,
            'goods_id': goods_id,
            'currency': currency,
            'days': days,
            'buff_price_type': type_,
            'with_sell_num': False, # setting it to True doesn't change anything...
        }
        r = self.make_request(url=url, method='get', params=params)
        return PriceHistoryResponse(**r)

    def get_price_table(self, game: SupportedGamesType) -> dict[str, int]:
        r = self.get_items_on_sale(game)
        total_page_count = r.data.total_page

        price_table = {}

        for page in range(1, total_page_count+1):
            r = self.get_items_on_sale(game, page)
            for item in r.data.items:
                price = int(float(item.sell_min_price) * 100)
                hash_name = item.market_hash_name
                price_table[hash_name] = price

            time.sleep(2)

        return price_table

