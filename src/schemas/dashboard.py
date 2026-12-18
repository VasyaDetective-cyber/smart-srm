from decimal import Decimal
from typing import Dict, Optional

from pydantic import BaseModel, Field

from src.models.models import DealStatus


class DashboardSummaryResponse(BaseModel):
    total_customers: int = Field(ge=0)
    open_deals_value: Decimal = Field(ge=0)
    expected_revenue: Decimal = Field(ge=0)
    win_rate: Optional[Decimal] = Field(default=None, ge=0, le=100)
    open_deals_count: int = Field(ge=0)
    won_deals_count: int = Field(ge=0)
    lost_deals_count: int = Field(ge=0)
    deals_by_status: Dict[DealStatus, int]
