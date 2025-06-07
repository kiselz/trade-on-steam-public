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

class BaseQuery(BaseModel):
    def to_dict(self) -> dict:
        """
        Convert the model to a dictionary suitable for query parameters.
        List fields are transformed to format: field[]=value1&field[]=value2
        """
        result = {}
        for field_name, field_value in self.model_dump(exclude_none=True).items():
            if isinstance(field_value, list):
                # For list fields, create entries with the format field[]=value
                for value in field_value:
                    key = f"{field_name}[]"
                    result.setdefault(key, []).append(str(value))
            else:
                # For non-list fields, just add them as is
                result[field_name] = str(field_value)
        
        return result

class MarketSearchRequestQuery(BaseQuery):
    cursor: Optional[str] = None
    game: Games
    float_from: Optional[float] = None
    float_to: Optional[float] = None
    only_unlocked: Optional[Literal[0, 1]] = None
    names: Optional[list[str]] = None
    price_from: Optional[float] = None
    price_to: Optional[float] = None
    sort_by: Optional[SortBy] = None
    unlock_days: Optional[list[UnlockDays]] = None
    

class MarketInfoRequestQuery(BaseQuery):
    custom_ids: list[str]
    purchase_ids: list[str]

class MarketHistoryRequestQuery(BaseQuery):
    page: Optional[int] = None
    end_unix_time: Optional[int] = None
    start_unix_time: Optional[int] = None

class MarketWithdrawAllRequestBody(BaseQuery):
    custom_ids: list[str]
    purchase_ids: list[int]
    partner: Optional[str] = None
    token: Optional[str] = None

class MarketWithdrawRequestBody(BaseQuery):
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

class MarketCheckAvailabilityRequestQuery(BaseQuery):
    ids: list[int]
