from typing import Literal
from ...utils import save_json
from ..steam.enums.enums import AppIds
from ...config import get_config
from .models import *
import httpx
import time


BASE_URL = 'https://lis-skins.com/'
MARKET_URL = f'{BASE_URL}market/'
API_URL = 'https://api.lis-skins.com/v1/'


SupportedAppIds = Literal[
        AppIds.CSGO,
        AppIds.DOTA2,
        AppIds.RUST
]

class LisSkins:
    def __init__(self, username: str) -> None:
        config = get_config()
        self.user_agent = config['lis_skins']['user_agent']
        self.cookies = config['lis_skins']['cookies']
        self.api_key = config['lis_skins']['api_keys'][username]

        self.client = httpx.Client()

    def make_request(self, get_json=True, put_auth_header=True, **kwargs):
        """
        General method for making requests.

        Params:
            The same as in the `requests.request` method
        """

        debug_enabled = {
            'proxies': {
                "http": "http://127.0.0.1:8080/",
                "https": "https://127.0.0.1:8080/",
            },
            'verify': False,
        }
        # kwargs.update(debug_enabled)
        if put_auth_header:
            headers = {
                'Authorization': f'Bearer {self.api_key}'
            }
            if kwargs.get('headers'):
                kwargs['headers'].update(headers)
            else:
                kwargs['headers'] = headers

        while True:
            r = self.client.request(**kwargs, timeout=130, follow_redirects=True)
            if r.status_code == 429:
                print(f'response status = 429, waiting 10 sec')
                time.sleep(10)
            elif r.status_code == 200:
                break
            else:
                js = r.json()
                raise Exception(js['error'])
        if get_json:
            return r.json()
        else:
            return r.text

    @classmethod
    def get_market_url(cls, hash_name: str, app_id: AppIds):
        hash_name = hash_name.replace('(', '').replace(')', '').replace('|', '')
        hash_name = hash_name.replace(' ', '-').lower()
        url = f'{BASE_URL}market/{app_id.name.lower()}/{hash_name}'
        return url
    
    def save_market_export(self, app_id: SupportedAppIds, 
                           type_: Literal['full', 'unlocked', 'locked'],
                           days_lock_count: int | None = None,
                           format_response: bool = True):
        if type_ == 'locked'and days_lock_count is None:
            raise Exception('Expected parameter `days_lock_count`, because you try to retireve locked skins')

        url = f'{BASE_URL}market_export_json/api_{app_id.name.lower()}'
        if type_ == 'full' or type_ == 'unlocked':
            url += f'_{type_}.json'
        elif type_ == 'locked':
            url += f'_lock_{days_lock_count}_days.json'
        else:
            raise Exception(f'Wrong value for `type` ({type_}), expected `full`, `unlocked`, `locked`')

        filename = url[url.rindex('/')+1:]

        export = self.make_request(method='get', url=url, put_auth_header=False)
        if export['status'] != 'success':
            raise Exception(f'did not manage to get market export, response: {export}')

        # convert from list of items to dict of items
        if not format_response:
            save_json(export, f'api/lis_skins/info/{filename}')
            return export
        
        items = {}    
        for item in export['items']:
            hash_name = item['name']
            price = item['price']
            id_ = item['id']
            
            if hash_name in items:
                items[hash_name]['item_listings'].append({
                    'price': price,
                    'id': id_,
                })
            else:
                items[hash_name] = {
                    'hash_name': hash_name,
                    'item_listings': [{
                        'price': price,
                        'id': id_,
                    }]
                }

        for _, entry in items.items():
            entry['item_listings'].sort(key=lambda listing: listing['price'])
        save_json(items, f'api/lis_skins/info/formatted_{filename}')
        print(f'saved lis skins market export to api/lis_skins/info/formatted_{filename}')
        return items

    def get_balance(self) -> UserBalanceResponse:
        url = f'{API_URL}user/balance'
        r = self.make_request(url=url, method='get')
        return UserBalanceResponse(**r)
            
    def buy_item(self, body: MarketBuyRequestBody) -> MarketBuyResponse:
        url = f'{API_URL}market/buy'
        r = self.make_request(url=url, method='post', json=body.model_dump_json())
        return MarketBuyResponse(**r)

    def search_skins(self, query: MarketSearchRequestQuery) -> MarketSearchResponse:
        url = f'{API_URL}market/search'
        r = self.make_request(url=url, method='get', params=query.model_dump_json())
        return MarketSearchResponse(**r)

    def get_purchased_skins_info(self, query: MarketInfoRequestQuery) -> MarketInfoResponse:
        url = f'{API_URL}market/info'
        r = self.make_request(url=url, method='get', params=query.model_dump_json())
        return MarketInfoResponse(**r)

    def get_skin_purchase_history(self, query: MarketHistoryRequestQuery) -> MarketHistoryResponse:
        url = f'{API_URL}market/history'
        r = self.make_request(url=url, method='get', params=query.model_dump_json())
        return MarketHistoryResponse(**r)

    def withdraw_all_unlocked_skins(self, body: MarketWithdrawAllRequestBody) -> MarketWithdrawAllResponse:
        url = f'{API_URL}market/withdraw-all'
        r = self.make_request(url=url, method='post', json=body.model_dump_json())
        return MarketWithdrawAllResponse(**r)

    def withdraw_unlocked_skins(self, body: MarketWithdrawRequestBody) -> MarketWithdrawResponse:
        url = f'{API_URL}market/withdraw'
        r = self.make_request(url=url, method='post', json=body.model_dump_json())
        return MarketWithdrawResponse(**r)

    def return_locked_skins(self, body: MarketReturnRequestBody) -> MarketReturnResponse:
        url = f'{API_URL}market/return'
        r = self.make_request(url=url, method='post', json=body.model_dump_json())
        return MarketReturnResponse(**r)

    def check_skin_availability_for_purchase(self, query: MarketCheckAvailabilityRequestQuery) -> MarketCheckAvailabilityResponse:
        url = f'{API_URL}market/check-availability'
        r = self.make_request(url=url, method='get', params=query.model_dump_json())
        return MarketReturnResponse(**r)
