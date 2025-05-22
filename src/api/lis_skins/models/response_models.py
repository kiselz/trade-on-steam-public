from pydantic import BaseModel
from typing import Literal, Optional
from datetime import datetime
from .models import Purchase, Skin, Pagination1, Pagination2

class UserBalanceResponse(BaseModel):
    data: dict[Literal['balance'], float]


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
    
class MarketBuyResponse(BaseModel):
    data: Purchase

class MarketSearchResponse(BaseModel):
    data: list[Skin]
    meta: Pagination1

class MarketInfoResponse(BaseModel):
    data: list[Purchase]

class MarketHistoryResponse(BaseModel):
    data: list[Purchase]
    meta: Pagination2

class MarketWithdrawAllResponse(BaseModel):
    data: list[Purchase]

class MarketWithdrawResponse(BaseModel):
    data: list[Purchase]

class MarketReturnResponse(BaseModel):
    data: list[Purchase]


class MarketCheckAvailabilityData(BaseModel):
    available_skins: dict[str, float]
    unavailable_skin_ids: list[int]
class MarketCheckAvailabilityResponse(BaseModel):
    data: MarketCheckAvailabilityData
