from pydantic import BaseModel
from typing import Optional, Literal
from datetime import datetime

PurchaseStatus = Literal[
    'wait_unlock', 'wait_accept', 'accepted', 'return', 
    'processing', 'wait_withdraw'
]
ReturnReason = Literal[
    'wait_withdraw_timeout', 'manual_cancel', 'trade_timeout', 
    'trade_create_error', 'trade_canceled'
]
Error = Literal[
    'unknown_error', 'invalid_trade_url', 'user_cant_trade', 
    'private_inventory', 'user_trade_ban', 'user_inventory_full'
]
class PurchasedSkin(BaseModel):
    id: int
    name: str
    item_float: Optional[float] = None
    unlock_at: Optional[datetime] = None
    item_asset_id: Optional[str] = None
    price: float
    status: PurchaseStatus
    return_reason: Optional[ReturnReason] = None
    return_charged_commission: Optional[float] = None
    error: Optional[Error] = None
    steam_trade_offer_id: Optional[str] = None
    steam_trade_offer_created_at: Optional[str] = None
    steam_trade_offer_expiry_at: Optional[str] = None
    steam_trade_offer_finished_at: Optional[str] = None


class Purchase(BaseModel):
    purchase_id: int
    steam_id: Optional[str] = None
    created_at: datetime
    custom_id: Optional[str] = None
    skins: list[PurchasedSkin]


class Sticker(BaseModel):
    name: str
    image: str
    wear: Optional[float] = None
    slot: Optional[int] = None

class Gem(BaseModel):
    identifiers: list[str]
    image_urls: list[str]
    name: str
    description: str
    color: str

class Skin(BaseModel):
    id: int
    name: str
    price: float
    unlock_at: Optional[datetime] = None
    item_class_id: str
    created_at: datetime
    item_float: Optional[str] = None
    name_tag: Optional[str] = None
    item_paint_index: Optional[int] = None
    item_paint_seed: Optional[int] = None
    stickers: Optional[list[Sticker]] = None
    gems: Optional[list[Gem]] = None
    styles: Optional[dict[str, bool]] = None
    item_asset_id: Optional[str] = None
    game_id: Optional[int] = None

class Pagination1(BaseModel):
    next_cursor: Optional[str] = None
    per_page: int

class Pagination2(BaseModel):
    current_page: int
    last_page: int
    per_page: int
    total: int
