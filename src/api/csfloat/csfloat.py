from ...config import get_config
from httpx import Client
from .models import *
from typing import Optional
from datetime import datetime
from urllib.parse import urlencode
import time



BASE_API_URL = 'https://csfloat.com/api/v1/'
BASE_URL = 'https://csfloat.com/'


class Csfloat:
    def __init__(self, username: str):
        config = get_config()
        try:
            self._api_key = config['csfloat']['api_keys'][username]
        except KeyError:
            self._api_key = ''

        # self._client = Client(proxy='http://127.0.0.1:8080', verify=False)
        self._client = Client()

        self._schema = self._get_schema()
        self._hash_name_to_skin_info: dict[str, InfoModels] = {}
        self._format_schema()

    def get_market_url(self, hash_name: str) -> str:
        skin_info = self.get_skin_info(hash_name)
        if skin_info is None:
            return ''

        url_params = urlencode(skin_info.model_dump())
        url = f'{BASE_URL}search?{url_params}'
        return url


    def make_request(self, get_json: bool = True, **kwargs):
        additional_headers = {
            'Authorization': f'{self._api_key}'
        }
        kwargs.setdefault('headers', {}).update(additional_headers)

        while True:
            r = self._client.request(**kwargs, timeout=130, follow_redirects=True)
            if r.status_code == 200:
                break
            elif r.status_code == 418:
                js = r.json()
                print(f'[Csfloat] request to "{kwargs["url"]}" did not succeed, response: {js}')
                return ErrorResponse(**js)

            # elif r.status_code == 429:
            #     print(f'[Csfloat] too many requests to {kwargs["url"]}, waiting 20 secs')
            #     time.sleep(20)
            #     continue

            r.raise_for_status()

        if get_json:
            return r.json()
        else:
            return r.text
    
    @classmethod
    def _get_api_url(cls, ending: str) -> str:
        return f'{BASE_API_URL}{ending}'

    def get_skin_info(self, hash_name: str) -> InfoModels | None:
        try:
            return self._hash_name_to_skin_info[hash_name]
        except KeyError:
            print(f'no skin info was found for "{hash_name}"')
            return None


    def get_listings(self, q: GetListingsQuery) -> GetListingsResponse:
        url = Csfloat._get_api_url('listings')
        r = self.make_request(method='get', url=url, params=q.model_dump(exclude_none=True))
        return GetListingsResponse(**r)

    def get_listings_by_hash_name(self, hash_name: str, q: Optional[GetListingsQuery] = None) -> GetListingsResponse | None:
        skin_info = self.get_skin_info(hash_name)
        if skin_info is None:
            return None

        if q is not None:
            args = {**q.model_dump(), **skin_info.model_dump()}
        else:
            args = {**skin_info.model_dump()}
            
        req_query = GetListingsQuery(**args)
        r = self.get_listings(req_query)
        return r

    # TODO: add paint_index query option
    def get_sales_graph(self, hash_name: str) -> GetSalesGraphResponse:
        url = Csfloat._get_api_url(f'history/{hash_name}/graph')
        r = self.make_request(method='get', url=url)
        if isinstance(r, ErrorResponse):
            return []

        history = [SaleGraphEntry(**entry) for entry in r]
        return history

    # TODO: add paint_index query option
    def get_sales(self, hash_name: str) -> GetSalesResponse:
        url = Csfloat._get_api_url(f'history/{hash_name}/sales')
        r = self.make_request(method='get', url=url)
        if isinstance(r, ErrorResponse):
            return []

        sales = [Sale(**entry) for entry in r]
        return sales

    def get_buy_orders(self, listing_id: str, limit: int = 10) -> GetBuyOrdersResponse:
        url = Csfloat._get_api_url(f'listings/{listing_id}/buy-orders')
        q = {
            'limit': limit
        }
        r = self.make_request(method='get', url=url, params=q)
        orders = [BuyOrder(**entry) for entry in r]
        return orders

    def get_buy_orders_by_hash_name(self, hash_name: str, limit: int = 10) -> GetBuyOrdersResponse:
        r = self.get_listings_by_hash_name(hash_name)
        if r is None:
            return []

        if len(r.data) == 0:
            return []

        listing_id = r.data[0].id
        return self.get_buy_orders(listing_id, limit)
    
    def _get_schema(self):
        url = Csfloat._get_api_url('schema')
        r = self.make_request(url=url, method='get')
        return r

    # TODO: omfg refactor that shit
    def _format_schema(self):
        # make sure these 2 fields exist. if they dont, this method will throw an exception
        self._schema
        self._hash_name_to_skin_info

        for item_type in list(ItemTypes):
            key = item_type.value

            if key == 'weapons':
                for def_index, weapon_info in self._schema[key].items():
                    weapon_name = weapon_info['name']
                    for paint_index, paint_info in weapon_info['paints'].items():
                        paint_name = paint_info['name']
                        if paint_name == 'Vanilla':
                            # vanilla paint exists only for knives
                            # vanilla paint skins only have normal & stattrak versions
                            hash_name = f'★ {weapon_name}'
                            skin_info = WeaponInfo(
                                def_index=def_index,
                                paint_index=paint_index,
                                category=1,
                            )
                            self._hash_name_to_skin_info[hash_name] = skin_info

                            stattrak_hash_name = f'★ StatTrak™ {weapon_name}'
                            stattrak_skin_info = skin_info.model_copy()
                            stattrak_skin_info.category = 2
                            self._hash_name_to_skin_info[stattrak_hash_name] = stattrak_skin_info
                            continue

                        for skin_condition in list(SkinCondition):
                            skin_condition_name = skin_condition.value[0]

                            hash_name = f'{weapon_name} | {paint_name} ({skin_condition_name})'
                            starred_hash_name = f'★ {hash_name}'
                            skin_info = WeaponInfo(
                                def_index=def_index,
                                paint_index=paint_index,
                                min_float=skin_condition.value[1],
                                max_float=skin_condition.value[2],
                                category=1,
                            )
                            key_hash_name = starred_hash_name if weapon_info['type'] == 'Knives' or weapon_info['type'] == 'Gloves' else hash_name
                            self._hash_name_to_skin_info[key_hash_name] = skin_info

                            if paint_info.get('stattrak'):
                                stattrak_hash_name = f'StatTrak™ {hash_name}'
                                starred_hash_name = f'★ {stattrak_hash_name}'
                                stattrak_skin_info = skin_info.model_copy()
                                stattrak_skin_info.category = 2
                                key_hash_name = starred_hash_name if weapon_info['type'] == 'Knives' or weapon_info['type'] == 'Gloves' else stattrak_hash_name
                                self._hash_name_to_skin_info[key_hash_name] = stattrak_skin_info
                            if paint_info.get('souvenir'):
                                souvenir_hash_name = f'Souvenir {hash_name}'
                                souvenir_skin_info = skin_info.model_copy()
                                souvenir_skin_info.category = 3
                                self._hash_name_to_skin_info[souvenir_hash_name] = souvenir_skin_info
                    

            elif key == 'music_kits':
                for music_kit_index, music_kit_info in self._schema[key].items():
                    hash_name = music_kit_info['market_hash_name']
                    skin_info = MusicKitInfo(music_kit_index=music_kit_index, category=1)
                    self._hash_name_to_skin_info[hash_name] = skin_info

                    stattrak_hash_name = f'StatTrak™ {hash_name}'
                    stattrak_skin_info = MusicKitInfo(music_kit_index=music_kit_index, category=2)
                    self._hash_name_to_skin_info[stattrak_hash_name] = stattrak_skin_info
            elif key == 'keychains':
                for keychain_index, keychain_info in self._schema[key].items():
                    hash_name = keychain_info['market_hash_name']
                    skin_info = KeychainInfo(keychain_index=keychain_index)
                    self._hash_name_to_skin_info[hash_name] = skin_info
            elif key == 'custom_stickers' or key == 'stickers':
                for sticker_index, sticker_info in self._schema[key].items():
                    hash_name_key = 'market_hash_name' if key == 'stickers' else 'name'
                    hash_name = sticker_info[hash_name_key]
                    skin_info = StickerInfo(sticker_index=str(sticker_index))
                    self._hash_name_to_skin_info[hash_name] = skin_info
            elif key == 'agents' or key == 'containers' or key == 'collectibles':
                for def_index, skin_info in self._schema[key].items():
                    hash_name = skin_info['market_hash_name']
                    if key == 'agents':
                        skin_info = AgentsInfo(def_index=def_index)
                    else:
                        skin_info = ContainersInfo(def_index=def_index)
                    self._hash_name_to_skin_info[hash_name] = skin_info

