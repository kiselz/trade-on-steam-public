from pydantic import BaseModel, model_validator
from typing import Optional, Literal


class MarketBuyRequestBody(BaseModel):
    ids: list[int]
    partner: str
    token: str

    max_price: Optional[float] = None
    custom_id: Optional[str] = None
    skip_unavailable: Optional[bool] = None


Games = Literal['csgo', 'dota2', 'rust']
SortBy = Literal['oldest', 'newest', 'lowest_price', 'highest_price']
UnlockDays = Literal[0, 1, 2, 3, 4, 5, 6, 7, 8]
class MarketSearchRequestQuery(BaseModel):
    cursor: Optional[str] = None
    game: Games
    float_from: Optional[float] = None
    float_to: Optional[float] = None
    only_locked: Optional[Literal[0, 1]] = None
    names: Optional[list[str]] = None
    price_from: Optional[float] = None
    price_to: Optional[float] = None
    sort_by: Optional[SortBy] = None
    unlock_days: Optional[list[UnlockDays]] = None

class MarketInfoRequestQuery(BaseModel):
    custom_ids: list[str]
    purchase_ids: list[str]

class MarketHistoryRequestQuery(BaseModel):
    page: int
    end_unix_time: int
    start_unix_time: int

class MarketWithdrawAllRequestBody(BaseModel):
    custom_ids: list[str]
    purchase_ids: list[int]
    partner: Optional[str] = None
    token: Optional[str] = None

class MarketWithdrawRequestBody(BaseModel):
    custom_id: Optional[str] = None
    purchase_id: Optional[int] = None
    partner: Optional[str] = None
    token: Optional[str] = None

    @model_validator(mode='after')
    def check_ids(self):
        if self.custom_id is None and self.purchase_id is None:
            raise Exception('At least "custom_id" or "purchase_id" fields should be set')
        return self

class MarketReturnRequestBody(BaseModel):
    pass

class MarketCheckAvailabilityRequestQuery(BaseModel):
    ids: list[int]
