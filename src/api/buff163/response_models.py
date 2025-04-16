from pydantic import BaseModel, StringConstraints, validator, ValidationError
from typing import Optional, TypeVar, Generic, Literal, Annotated


SupportedGamesType = Literal['csgo', 'dota2']

# U1077284134, U1078007581, ...
UserId = Annotated[str, StringConstraints(pattern=r'^U\d+$')]

PriceHistoryDays = Literal[7, 30, 180]

# 1 = sale prices, 2 = listing prices
PriceHistoryType = Literal[1, 2]

PriceHistoryCurrency = Literal['CNY', 'USD', 'RUB', 'GBP', 'EUR']


"""
all responses follow the same structure with type of the data field being different
"""
T = TypeVar('T')
class BuffResponse(BaseModel, Generic[T]):
    code: str
    msg: Optional[str] = None
    data: T

"""
goods endpoint
"""
class GoodsTagModel(BaseModel):
    category: str
    id: Optional[int] = None
    internal_name: str
    localized_name: str

class GoodsTag(BaseModel):
    category: Optional[GoodsTagModel] = None
    category_group: Optional[GoodsTagModel] = None
    exterior: Optional[GoodsTagModel] = None
    item_set: Optional[GoodsTagModel] = None
    quality: GoodsTagModel
    rarity: GoodsTagModel
    type: GoodsTagModel
    weapon: Optional[GoodsTagModel] = None
    weapon_case: Optional[GoodsTagModel] = None

class GoodsInfo(BaseModel):
    tags: GoodsTag

class GoodsDataItemInfo(BaseModel):
    icon_url: str
    item_id: Optional[str] = None
    original_icon_url: str
    steam_price: str
    steam_price_cny: str
    info: GoodsInfo

class GoodsDataItem(BaseModel):
    appid: int
    bookmarked: bool
    buy_max_price: str
    buy_num: int
    can_bargain: bool
    can_search_by_tournament: bool
    description: Optional[str] = None
    game: str
    goods_info: GoodsDataItemInfo
    has_buff_price_history: bool
    id: int
    is_charm: bool
    keychain_color_img: Optional[str] = None
    market_hash_name: str
    market_min_price: str
    min_rent_unit_price: str
    min_security_price: str
    name: str
    quick_price: str
    rent_num: int
    rent_unit_reference_price: str
    sell_min_price: str
    sell_num: int
    sell_reference_price: str
    short_name: str
    steam_market_url: str
    transacted_num: int

class GoodsData(BaseModel):
    page_num: int
    page_size: int
    total_count: int
    total_page: int
    items: list[GoodsDataItem]

class GoodsResponse(BuffResponse[GoodsData]):
    pass

"""
end of goods endpoint
"""

"""
Sell orders endpoint
"""
class SellOrdersUserInfo(BaseModel):
    avatar: Optional[str] = None
    avatar_safe: str
    is_auto_accept: bool
    is_premium_vip: bool
    nickname: str
    seller_level: int
    shop_id: str
    user_id: str
    v_types: Optional[str] = None

class SellOrdersPreviewScreenshots(BaseModel):
    bg_img: str
    selling: bool

class SellOrdersItemInfo(BaseModel):
    allow_bargain: bool
    allow_bargain_chat: bool
    appid: int
    asset_info: dict
    background_image_url: str
    bookmarked: bool
    can_bargain: bool
    can_bargain_chat: bool
    can_use_inspect_trn_url: bool
    cannot_bargain_reason: str
    created_at: int
    description: str
    featured: int
    fee: str
    fold_asset_count: Optional[int] = None
    fold_unique_key: Optional[str] = None
    game: SupportedGamesType
    goods_id: int
    id: str
    img_src: str
    income: str
    mode: int
    order_type: int
    price: float
    recent_average_duration: int
    recent_deliver_rate: int
    state: int
    sticker_premium: Optional[float] = None
    supported_pay_methods: list[int]
    tradable_cooldown: Optional[str] = None
    updated_at: int
    user_id: str

class SellOrdersGoodInfo(BaseModel):
    appid: int
    can_3d_inspect: bool
    can_inspect: bool
    description: Optional[str]
    game: SupportedGamesType
    goods_id: int
    icon_url: str
    is_charm: bool
    item_id: Optional[int] = None
    keychain_color_img: Optional[str] = None
    market_hash_name: str
    market_min_price: str
    name: str
    original_icon_url: str
    sell_min_price: str
    sell_reference_price: str
    short_name: str
    steam_price: str
    steam_price_cny: str
    tags: GoodsTag


class SellOrdersData(BaseModel):
    fop_str: str
    goods_info_icon_url: str
    goods_infos: dict[int, SellOrdersGoodInfo]

    # {U1078007581: true, U1079470417: true, ...}
    has_market_stores: dict[UserId, bool]

    items: list[SellOrdersItemInfo]
    page_num: int
    page_size: int
    preview_screenshots: SellOrdersPreviewScreenshots
    show_game_cms_icon: bool
    show_pay_method_icon: bool
    sort_by: str
    src_url_background: str
    total_count: int
    total_page: int
    user_infos: dict[UserId, SellOrdersUserInfo]


class SellOrdersResponse(BuffResponse[SellOrdersData]):
    pass

"""
End of sellorders endpoint
"""


"""
price history endpoint
"""
class PriceHistoryEntry(BaseModel):
    timestamp: int
    price: float

class PriceHistoryData(BaseModel):
    currency: str
    currency_symbol: str
    days: int
    price_history: list[PriceHistoryEntry] 
    price_type: str
    steam_price_currency: str

    # raw price history looks like this: [[timestamp, price], ...]
    # this validator converts arrays to the PriceHistoryEntry model
    # and ofc validates the array of timestamps and prices
    @validator("price_history", pre=True)
    def parse_price_history(cls, history):
        if not isinstance(history, list):
            raise ValidationError.from_exception_data(
                title='PriceHistoryData.price_history',
                line_errors=[{
                    'type': 'PriceHistoryData.price_history',
                    'loc': ('price_history',),
                    'input': history,
                    'ctx': {'error': 'Expected a list at price_history field'},
                }]
            )

        parsed_history = []
        for i, entry in enumerate(history):
            if not isinstance(entry, list) or len(entry) != 2:
                raise ValidationError.from_exception_data(
                    title=f'PriceHsotyData.price_history[{i}]',
                    line_errors=[{
                        'type': f'PriceHsotyData.price_history[{i}]',
                        'loc': ('price_history', i),
                        'input': entry,
                        'ctx': {'error': 'Expected a tuple of [timestamp, price]'}
                    }]
                )
            parsed_history.append(PriceHistoryEntry(timestamp=entry[0], price=entry[1]))
        return parsed_history
        
class PriceHistoryResponse(BuffResponse[PriceHistoryData]):
    pass

"""
end of price history endpoint
"""
