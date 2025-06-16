from pydantic import BaseModel, field_serializer
from typing import Callable, Optional


class TmMarketInfo(BaseModel):
    tm_market_url: str 
    tm_market_daily_sale_rate: float
    tm_market_supply_24h: int
    tm_market_supply_72h: int
    tm_market_supply_7d: int
    tm_market_dates_24h: str
    tm_market_dates_72h: str
    tm_market_dates_7d: str
    tm_market_supply_count_inaccuracy: bool
    tm_market_sell_orders_on_buy_day: list

    def as_dict(self) -> dict:
        return self.model_dump(mode='json')

class SteamMarketInfo(BaseModel):
    steam_market_url: str
    steam_market_last_week_avg_price: int
    steam_market_last_week_sale_amount: int
    steam_market_last_week_price_change: float
    steam_market_last_month_avg_price: int
    steam_market_last_month_sale_amount: int
    steam_market_last_month_price_change: float

    def as_dict(self) -> dict:
        return self.model_dump(mode='json')

class ItemInfo(BaseModel):
    market_hash_name: str
    tm_market_info: Optional[TmMarketInfo] = None
    steam_market_info: Optional[SteamMarketInfo] = None
    # steam_to_tm_roi: list[float]

    def as_dict(self) -> dict:
        return self.model_dump(mode='json')
    
    @field_serializer('tm_market_info')
    def serialize_tm_market_info(self, tm_market_info: TmMarketInfo) -> dict | None:
        return tm_market_info.as_dict() if tm_market_info is not None else None
    
    @field_serializer('steam_market_info')
    def serialize_steam_market_info(self, steam_market_info: SteamMarketInfo) -> dict | None:
        return steam_market_info.as_dict() if steam_market_info is not None else None

TradingStrategy = Callable[[list[ItemInfo]], bool]
