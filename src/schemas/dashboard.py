from decimal import Decimal
from typing import Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from src.models.models import DealStatus


class DashboardForecastResponse(BaseModel):
    expected_revenue: Decimal = Field(ge=0)
    conservative_revenue: Decimal = Field(ge=0)
    optimistic_revenue: Decimal = Field(ge=0)
    uncertainty: Decimal = Field(ge=0)
    risk_percent: Decimal = Field(ge=0, le=100)
    confidence_level: int = Field(ge=1, le=99)


class DashboardTrendPoint(BaseModel):
    period: str
    deals_count: int = Field(ge=0)
    pipeline_value: Decimal = Field(ge=0)
    expected_revenue: Decimal = Field(ge=0)
    won_revenue: Decimal = Field(ge=0)


class DashboardStageConversion(BaseModel):
    from_stage: DealStatus
    to_stage: DealStatus
    entered_count: int = Field(ge=0)
    progressed_count: int = Field(ge=0)
    conversion_percent: Optional[Decimal] = Field(default=None, ge=0, le=100)


class DashboardStageDuration(BaseModel):
    stage: DealStatus
    average_days: Optional[Decimal] = Field(default=None, ge=0)
    deals_count: int = Field(ge=0)


class DashboardForecastAccuracy(BaseModel):
    predicted_revenue: Decimal = Field(ge=0)
    actual_revenue: Decimal = Field(ge=0)
    absolute_error: Decimal = Field(ge=0)
    accuracy_percent: Optional[Decimal] = Field(default=None, ge=0, le=100)
    closed_deals_count: int = Field(ge=0)


class DashboardRiskDeal(BaseModel):
    id: UUID
    title: str
    customer_name: str
    amount: Decimal = Field(ge=0)
    probability: int = Field(ge=0, le=100)
    status: DealStatus
    risk_value: Decimal = Field(ge=0)


class DashboardAnalyticsResponse(BaseModel):
    monthly_trend: List[DashboardTrendPoint]
    stage_conversion: List[DashboardStageConversion]
    stage_durations: List[DashboardStageDuration]
    forecast_accuracy: DashboardForecastAccuracy
    risk_deals: List[DashboardRiskDeal]


class DashboardSummaryResponse(BaseModel):
    total_customers: int = Field(ge=0)
    open_deals_value: Decimal = Field(ge=0)
    expected_revenue: Decimal = Field(ge=0)
    win_rate: Optional[Decimal] = Field(default=None, ge=0, le=100)
    open_deals_count: int = Field(ge=0)
    won_deals_count: int = Field(ge=0)
    lost_deals_count: int = Field(ge=0)
    deals_by_status: Dict[DealStatus, int]
    pipeline_value_by_status: Dict[DealStatus, Decimal]
    expected_revenue_by_status: Dict[DealStatus, Decimal]
    forecast: DashboardForecastResponse
    analytics: DashboardAnalyticsResponse
