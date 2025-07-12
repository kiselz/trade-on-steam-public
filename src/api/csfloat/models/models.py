from pydantic import BaseModel
from enum import Enum
from typing import Optional, List, Literal, TypeAlias
from datetime import datetime



# ================== Listings Models ====================

# '' - Beast Deals
SortBy = Literal['', 'highest_discount', 'most_recent', 'lowest_price', 
                 'highest_price', 'lowest_float', 'highest_float', 
                 'float_rank', 'expires_soon', 'num_bids'
]
Category = Literal[1, 2, 3] # normal=1, stattrak=2, souvenir=3
Rarity = Literal[1, 2, 3, 4, 5, 6, 7] # consumer=1, industrial=2, milspec=3, restricted=4, classified=5, covert=6, contraband=7
ListingType = Literal['buy_now', 'auction', ''] # '' - All
ListingState = Literal['listed']


class Statistics(BaseModel):
    median_trade_time: int
    total_avoided_trades: int
    total_failed_trades: int
    total_trades: int
    total_verified_trades: int


class Seller(BaseModel):
    avatar: Optional[str] = None
    away: bool
    flags: int
    has_valid_steam_api_key: bool
    online: bool
    stall_public: Optional[bool] = None
    statistics: Statistics
    steam_id: Optional[str] = None
    username: Optional[str] = None
    obfuscated_id: Optional[str] = None


class Reference(BaseModel):
    base_price: int
    float_factor: Optional[float] = None
    predicted_price: int
    quantity: int
    last_updated: datetime


class StickerReference(BaseModel):
    price: int
    quantity: int
    updated_at: datetime


class Sticker(BaseModel):
    stickerId: int
    slot: int
    icon_url: str
    name: str
    reference: Optional[StickerReference] = None


class Fade(BaseModel):
    seed: int
    percentage: float
    rank: int
    type: str


class BlueGem(BaseModel):
    playside_blue: Optional[float] = None
    playside_purple: Optional[float] = None
    playside_gold: Optional[float] = None
    backside_blue: Optional[float] = None
    backside_purple: Optional[float] = None
    backside_gold: Optional[float] = None


class Item(BaseModel):
    asset_id: str
    def_index: int
    paint_index: Optional[int] = None
    paint_seed: Optional[int] = None
    float_value: Optional[float] = None
    icon_url: str
    d_param: Optional[str] = None
    is_stattrak: Optional[bool] = None
    is_souvenir: Optional[bool] = None
    rarity: int
    quality: Optional[int] = None
    market_hash_name: str
    low_rank: Optional[int] = None
    high_rank: Optional[int] = None
    tradable: int
    inspect_link: Optional[str] = None
    cs2_screenshot_id: Optional[str] = None
    cs2_screenshot_at: Optional[datetime] = None
    is_commodity: bool
    type: str
    rarity_name: str
    type_name: str
    item_name: str
    wear_name: Optional[str] = None
    phase: Optional[str] = None
    description: Optional[str] = None
    serialized_inspect: Optional[str] = None
    gs_sig: Optional[str] = None
    collection: Optional[str] = None
    stickers: Optional[List[Sticker]] = None
    fade: Optional[Fade] = None
    blue_gem: Optional[BlueGem] = None
    badges: Optional[List[str]] = None


class TopBid(BaseModel):
    id: str
    created_at: datetime
    price: int
    contract_id: str
    state: str
    obfuscated_buyer_id: str


class AuctionDetails(BaseModel):
    reserve_price: int
    top_bid: Optional[TopBid] = None
    expires_at: datetime
    min_next_bid: int


class Listing(BaseModel):
    id: str
    created_at: datetime
    type: ListingType
    price: int
    description: Optional[str] = None
    state: ListingState
    seller: Seller
    reference: Reference
    item: Item
    is_seller: bool
    min_offer_price: Optional[int] = None
    max_offer_discount: Optional[int] = None
    is_watchlisted: bool
    watchers: int
    auction_details: Optional[AuctionDetails] = None

# ================== End Of Listings Models ====================

# ================== History Models ====================
SaleState = Literal['sold']

class SaleGraphEntry(BaseModel):
    count: int
    day: datetime
    avg_price: float # in cents


class Sale(BaseModel):
    id: int
    created_at: datetime
    type: ListingType
    price: int
    state: SaleState
    reference: Reference
    item: Item
    is_seller: bool
    is_watchlisted: bool
    watchers: int
    sold_at: datetime

# ================== End Of History Models ====================

# ================== Buy Orders Models ====================
class BuyOrder(BaseModel):
    market_hash_name: Optional[str] = None
    expression: Optional[str] = None
    qty: int
    price: int # in cents

# ================== End Of Buy Orders Models ====================



# ================== Item Schema Models ====================
class SkinInfo(BaseModel):
    min_float: Optional[float] = None # 0 <= min_float <= max_float <= 1
    max_float: Optional[float] = None # 0 <= min_float <= max_float <= 1
    paint_index: Optional[int] = None
    def_index: Optional[int] = None
    sticker_index: Optional[str] = None
    music_kit_index: Optional[int] = None
    keychain_index: Optional[int] = None
    category: Optional[Category] = None

class StickerInfo(BaseModel):
    sticker_index: str

class WeaponInfo(BaseModel):
    min_float: Optional[float] = 0  # 0 <= min_float <= max_float <= 1
    max_float: Optional[float] = 1  # 0 <= min_float <= max_float <= 1
    paint_index: int 
    def_index: int 
    category: Category 

class MusicKitInfo(BaseModel):
    music_kit_index: int
    category: Category # normal=1 or stattrak=2

class KeychainInfo(BaseModel):
    keychain_index: int

class ContainersInfo(BaseModel):
    def_index: int

class AgentsInfo(BaseModel):
    def_index: int

InfoModels = StickerInfo | WeaponInfo | MusicKitInfo | KeychainInfo | ContainersInfo | AgentsInfo


# skin condition -> tuple(name, min_float, max_float)
class SkinCondition(Enum):
    FactoryNew = ("Factory New", 0.0, 0.07)
    MinimalWear = ("Minimal Wear", 0.07, 0.15)
    FieldTested = ("Field-Tested", 0.15, 0.38)
    WellWorn = ("Well-Worn", 0.38, 0.45)
    BattleScarred = ("Battle-Scarred", 0.45, 1.)

# all types of items that have a hash name
# name -> key in item's schema v2
class ItemTypes(Enum):
    Agents = 'agents'
    Keychains = 'keychains'
    Pins = 'collectibles'
    Containers = 'containers'
    MusicKits = 'music_kits'
    Stickers = 'stickers'
    CustomStickers = 'custom_stickers'
    Weapons = 'weapons'

# ================== End Of Item Schema Models ====================
