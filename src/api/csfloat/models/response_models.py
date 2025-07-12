from pydantic import BaseModel
from typing import List
from .models import *


class ErrorResponse(BaseModel):
    message: str
    code: int

class GetListingsResponse(BaseModel):
    data: List[Listing]
    cursor: Optional[str] = None

GetSalesGraphResponse = List[SaleGraphEntry]

GetSalesResponse = List[Sale]

GetBuyOrdersResponse = List[BuyOrder]

