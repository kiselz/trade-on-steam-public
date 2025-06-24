from pydantic import BaseModel
from .models import SortBy, Category, Rarity, ListingType
from typing import Optional
from enum import Enum

class BaseQuery(BaseModel):
    pass

class GetListingsQuery(BaseQuery):
    limit: int = 40
    sort_by: Optional[SortBy] = None # equals "BestDeals" if not specified
    min_float: Optional[float] = None # 0 <= min_float <= max_float <= 1
    max_float: Optional[float] = None # 0 <= min_float <= max_float <= 1
    min_price: Optional[int] = None # in cents
    max_price: Optional[int] = None # in cents
    category: Optional[Category] = None
    paint_seed: Optional[int] = None # 0 <= paint_seed <= 1000
    paint_index: Optional[int] = None
    rarity: Optional[Rarity] = None
    type: Optional[ListingType] = None # equals "All" if not specified
    def_index: Optional[int] = None
    sticker_index: Optional[str] = None
    music_kit_index: Optional[int] = None
    keychain_index: Optional[int] = None
    min_ref_qty: Optional[int] = None # "exclude rare items" option. i guess it specifies the minimum quantity amount...
