from pydantic import BaseModel, model_validator
from typing import Optional, Literal, Self


class MarketBuyRequestBody(BaseModel):
    ids: list[int]
    partner: str
    token: str

    max_price: Optional[float]
    custom_id: Optional[str]
    skip_unavailable: Optional[bool]


Games = Literal['csgo', 'dota2', 'rust']
SortBy = Literal['oldest', 'newest', 'lowest_price', 'highest_price']
UnlockDays = Literal[0, 1, 2, 3, 4, 5, 6, 7, 8]
class MarketSearchRequestQuery(BaseModel):
    cursor: Optional[str]
    game: Games
    float_from: Optional[float]
    float_to: Optional[float]
    only_locked: Optional[Literal[0, 1]]
    names: Optional[list[str]]
    price_from: Optional[float]
    price_to: Optional[float]
    sort_by: Optional[SortBy]
    unlock_days: Optional[list[UnlockDays]]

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
    partner: Optional[str]
    token: Optional[str]

class MarketWithdrawRequestBody(BaseModel):
    custom_id: Optional[str]
    purchase_id: Optional[int]
    partner: Optional[str]
    token: Optional[str]

    @model_validator(mode='after')
    def check_ids(self) -> Self:
        if self.custom_id is None and self.purchase_id is None:
            raise Exception('At least "custom_id" or "purchase_id" fields should be set')
        return self

class MarketReturnRequestBody(BaseModel):
    pass

class MarketCheckAvailabilityRequestQuery(BaseModel):
    ids: list[int]
