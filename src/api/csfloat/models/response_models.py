from pydantic import BaseModel
from typing import List
from .models import *


class GetListingsResponse(BaseModel):
    data: List[Listing]
    cursor: Optional[str] = None

GetSalesGraphResponse = List[SaleGraphEntry]

GetSalesResponse = List[Sale]

GetBuyOrdersResponse = List[BuyOrder]
