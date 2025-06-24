from pydantic import BaseModel
from typing import List
from .models import *


class GetListingsResponse(BaseModel):
    data: List[Listing]
    cursor: str

GetSalesGraphResponse = List[SaleGraphEntry]

GetSalesResponse = List[Sale]

GetBuyOrdersResponse = List[BuyOrder]
