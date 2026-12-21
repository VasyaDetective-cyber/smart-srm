from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from uuid import UUID

from sqlalchemy import case, cast, func, select
from sqlalchemy.orm import Session
from sqlalchemy.types import Numeric

from src.models.models import Customer, Deal, DealStageHistory, DealStatus, User
from src.schemas.dashboard import (
    DashboardAnalyticsResponse,
    DashboardForecastAccuracy,
    DashboardForecastResponse,
    DashboardRiskDeal,
    DashboardStageConversion,
    DashboardStageDuration,
    DashboardSummaryResponse,
    DashboardTrendPoint,
)


MONEY_QUANTUM = Decimal("0.01")
STAGE_ORDER = [DealStatus.new, DealStatus.qualified, DealStatus.proposal, DealStatus.negotiation, DealStatus.won, DealStatus.lost]
STAGE_TRANSITIONS = [
    (DealStatus.new, DealStatus.qualified),
    (DealStatus.qualified, DealStatus.proposal),
    (DealStatus.proposal, DealStatus.negotiation),
    (DealStatus.negotiation, DealStatus.won),
    (DealStatus.negotiation, DealStatus.lost),
]


def _money(value: object) -> Decimal:
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def _validate_owner_filter(db: Session, owner_id: UUID) -> None:
    owner = db.execute(
        select(User.id).where(
            User.id == owner_id,
            User.role == "Manager",
            User.deleted_at.is_(None),
        )
    ).scalar_one_or_none()
    if owner is None:
        raise ValueError("Manager not found")


def _scope_filter(query, current_user: User, owner_id: Optional[UUID]):
    query = query.join(Customer, Deal.customer_id == Customer.id).where(
        Deal.deleted_at.is_(None),
        Customer.deleted_at.is_(None),
    )
    if owner_id is not None:
        query = query.where(Deal.owner_id == owner_id)
    return query


def _month_keys(count: int = 6) -> list[tuple[int, int, str]]:
    now = datetime.now(timezone.utc)
    year, month = now.year, now.month
    result = []
    for offset in range(count - 1, -1, -1):
        current_year, current_month = year, month - offset
        while current_month <= 0:
            current_year -= 1
            current_month += 12
        while current_month > 12:
            current_year += 1
            current_month -= 12
        result.append((current_year, current_month, f"{current_year:04d}-{current_month:02d}"))
    return result


def _dashboard_analytics(db: Session, current_user: User, dashboard_owner_id: Optional[UUID]) -> DashboardAnalyticsResponse:
    open_statuses = (DealStatus.won, DealStatus.lost)
    probability_ratio = cast(Deal.probability, Numeric(5, 2)) / Decimal("100")
    expected_expression = Deal.amount * probability_ratio

    month_keys = _month_keys()
    trend = {
        key: {"deals_count": 0, "pipeline_value": Decimal("0"), "expected_revenue": Decimal("0"), "won_revenue": Decimal("0")}
        for _, _, key in month_keys
    }
    # Reuse one labeled expression. A second to_char() call becomes a different
    # SQL parameter, and PostgreSQL then rejects the GROUP BY as a mismatch.
    created_period = func.to_char(Deal.created_at, "YYYY-MM").label("period")
    created_query = _scope_filter(
        select(
            created_period,
            func.count(Deal.id),
            func.coalesce(func.sum(Deal.amount), Decimal("0")),
            func.coalesce(func.sum(case((Deal.status.not_in(open_statuses), expected_expression), else_=Decimal("0"))), Decimal("0")),
        ),
        current_user,
        dashboard_owner_id,
    ).group_by(created_period)
    for period, count, value, expected in db.execute(created_query).all():
        if period in trend:
            trend[period].update(deals_count=int(count), pipeline_value=_money(value), expected_revenue=_money(expected))

    won_period = func.to_char(Deal.closed_at, "YYYY-MM").label("period")
    won_query = _scope_filter(
        select(
            won_period,
            func.coalesce(func.sum(Deal.amount), Decimal("0")),
        ),
        current_user,
        dashboard_owner_id,
    ).where(Deal.status == DealStatus.won, Deal.closed_at.is_not(None)).group_by(won_period)
    for period, value in db.execute(won_query).all():
        if period in trend:
            trend[period]["won_revenue"] = _money(value)

    history_query = (
        select(DealStageHistory.deal_id, DealStageHistory.status, DealStageHistory.entered_at, DealStageHistory.left_at)
        .join(Deal, DealStageHistory.deal_id == Deal.id)
        .join(Customer, Deal.customer_id == Customer.id)
        .where(Deal.deleted_at.is_(None), Customer.deleted_at.is_(None))
    )
    if dashboard_owner_id is not None:
        history_query = history_query.where(Deal.owner_id == dashboard_owner_id)
    history_rows = db.execute(history_query).all()
    by_deal: dict[UUID, set[DealStatus]] = {}
    durations: dict[DealStatus, list[Decimal]] = {status: [] for status in STAGE_ORDER}
    now = datetime.now(timezone.utc)
    for deal_id, stage, entered_at, left_at in history_rows:
        by_deal.setdefault(deal_id, set()).add(stage)
        if entered_at:
            entered = entered_at if entered_at.tzinfo else entered_at.replace(tzinfo=timezone.utc)
            ended = left_at if left_at else now
            ended = ended if ended.tzinfo else ended.replace(tzinfo=timezone.utc)
            durations[stage].append(Decimal(str(max((ended - entered).total_seconds(), 0) / 86400)))

    conversions = []
    for from_stage, to_stage in STAGE_TRANSITIONS:
        entered_count = sum(1 for stages in by_deal.values() if from_stage in stages)
        progressed_count = sum(1 for stages in by_deal.values() if from_stage in stages and to_stage in stages)
        conversion = None
        if entered_count:
            conversion = (Decimal(progressed_count) / Decimal(entered_count) * Decimal("100")).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)
        conversions.append(DashboardStageConversion(
            from_stage=from_stage,
            to_stage=to_stage,
            entered_count=entered_count,
            progressed_count=progressed_count,
            conversion_percent=conversion,
        ))

    stage_durations = []
    for stage in STAGE_ORDER:
        values = durations[stage]
        average = None
        if values:
            average = (sum(values) / Decimal(len(values))).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)
        stage_durations.append(DashboardStageDuration(stage=stage, average_days=average, deals_count=len(values)))

    closed_query = _scope_filter(
        select(Deal.status, Deal.amount, Deal.probability),
        current_user,
        dashboard_owner_id,
    ).where(Deal.status.in_((DealStatus.won, DealStatus.lost)))
    closed_rows = db.execute(closed_query).all()
    predicted = sum((Decimal(str(amount)) * Decimal(probability) / Decimal("100") for _, amount, probability in closed_rows), Decimal("0"))
    actual = sum((Decimal(str(amount)) for status, amount, _ in closed_rows if status == DealStatus.won), Decimal("0"))
    error = abs(predicted - actual)
    accuracy = None
    denominator = max(predicted, actual)
    if denominator:
        accuracy = max(Decimal("0"), Decimal("100") - error / denominator * Decimal("100")).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)

    risk_query = _scope_filter(
        select(Deal, Customer.name),
        current_user,
        dashboard_owner_id,
    ).where(Deal.status.not_in(open_statuses)).order_by(Deal.amount.desc()).limit(100)
    risk_rows = []
    for deal, customer_name in db.execute(risk_query).all():
        risk_value = (Decimal(str(deal.amount)) * (Decimal("1") - Decimal(deal.probability) / Decimal("100"))).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)
        risk_rows.append((risk_value, DashboardRiskDeal(
            id=deal.id,
            title=deal.title,
            customer_name=customer_name,
            amount=_money(deal.amount),
            probability=deal.probability,
            status=deal.status,
            risk_value=risk_value,
        )))
    risk_deals = [item for _, item in sorted(risk_rows, key=lambda pair: pair[0], reverse=True)[:5]]

    return DashboardAnalyticsResponse(
        monthly_trend=[DashboardTrendPoint(period=period, **values) for _, _, period in month_keys for values in [trend[period]]],
        stage_conversion=conversions,
        stage_durations=stage_durations,
        forecast_accuracy=DashboardForecastAccuracy(
            predicted_revenue=_money(predicted),
            actual_revenue=_money(actual),
            absolute_error=_money(error),
            accuracy_percent=accuracy,
            closed_deals_count=len(closed_rows),
        ),
        risk_deals=risk_deals,
    )


def get_summary(
    db: Session,
    current_user: User,
    owner_id: Optional[UUID] = None,
) -> DashboardSummaryResponse:
    if current_user.role != "Admin":
        if owner_id is not None and owner_id != current_user.id:
            raise PermissionError("Managers can only view their own dashboard")
        dashboard_owner_id = current_user.id
    else:
        if owner_id is not None:
            _validate_owner_filter(db, owner_id)
        dashboard_owner_id = owner_id

    customer_query = select(func.count(Customer.id)).where(Customer.deleted_at.is_(None))
    if dashboard_owner_id is not None:
        customer_query = customer_query.where(Customer.owner_id == dashboard_owner_id)
    total_customers = int(db.execute(customer_query).scalar_one() or 0)

    open_statuses = (DealStatus.won, DealStatus.lost)
    probability = cast(Deal.probability, Numeric(5, 2))
    probability_ratio = probability / Decimal("100")
    expected_revenue_expression = Deal.amount * probability_ratio
    variance_expression = Deal.amount * Deal.amount * probability_ratio * (Decimal("1") - probability_ratio)
    deal_aggregate_query = select(
        func.coalesce(
            func.sum(case((Deal.status.not_in(open_statuses), Deal.amount), else_=Decimal("0"))),
            Decimal("0"),
        ).label("open_deals_value"),
        func.coalesce(
            func.sum(
                case(
                    (
                        Deal.status.not_in(open_statuses),
                        Deal.amount * probability / Decimal("100"),
                    ),
                    else_=Decimal("0"),
                )
            ),
            Decimal("0"),
        ).label("expected_revenue"),
        func.coalesce(
            func.sum(
                case(
                    (Deal.status.not_in(open_statuses), variance_expression),
                    else_=Decimal("0"),
                )
            ),
            Decimal("0"),
        ).label("expected_revenue_variance"),
        func.count(case((Deal.status.not_in(open_statuses), 1))).label("open_deals_count"),
        func.count(case((Deal.status == DealStatus.won, 1))).label("won_deals_count"),
        func.count(case((Deal.status == DealStatus.lost, 1))).label("lost_deals_count"),
    ).select_from(Deal).join(Customer, Deal.customer_id == Customer.id).where(
        Deal.deleted_at.is_(None),
        Customer.deleted_at.is_(None),
    )
    if dashboard_owner_id is not None:
        deal_aggregate_query = deal_aggregate_query.where(Deal.owner_id == dashboard_owner_id)

    aggregate = db.execute(deal_aggregate_query).one()

    status_query = (
        select(
            Deal.status,
            func.count(Deal.id),
            func.coalesce(func.sum(Deal.amount), Decimal("0")),
            func.coalesce(
                func.sum(
                    case(
                        (
                            Deal.status.not_in(open_statuses),
                            expected_revenue_expression,
                        ),
                        else_=Decimal("0"),
                    )
                ),
                Decimal("0"),
            ),
        )
        .join(Customer, Deal.customer_id == Customer.id)
        .where(
            Deal.deleted_at.is_(None),
            Customer.deleted_at.is_(None),
        )
        .group_by(Deal.status)
    )
    if dashboard_owner_id is not None:
        status_query = status_query.where(Deal.owner_id == dashboard_owner_id)

    status_counts = {status: 0 for status in DealStatus}
    status_values = {status: Decimal("0.00") for status in DealStatus}
    expected_values = {status: Decimal("0.00") for status in DealStatus}
    for status, count, value, expected in db.execute(status_query).all():
        status_counts[status] = int(count)
        status_values[status] = _money(value)
        expected_values[status] = _money(expected)

    won_count = int(aggregate.won_deals_count or 0)
    lost_count = int(aggregate.lost_deals_count or 0)
    closed_count = won_count + lost_count
    win_rate = None
    if closed_count:
        win_rate = (Decimal(won_count) / Decimal(closed_count) * Decimal("100")).quantize(
            MONEY_QUANTUM,
            rounding=ROUND_HALF_UP,
        )

    open_value = _money(aggregate.open_deals_value)
    expected_revenue = _money(aggregate.expected_revenue)
    variance = max(Decimal("0"), Decimal(str(aggregate.expected_revenue_variance or 0)))
    uncertainty = variance.sqrt().quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)
    confidence_multiplier = Decimal("1.96")
    conservative_revenue = max(
        Decimal("0"),
        expected_revenue - confidence_multiplier * uncertainty,
    ).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)
    optimistic_revenue = min(
        open_value,
        expected_revenue + confidence_multiplier * uncertainty,
    ).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)
    risk_percent = Decimal("0.00")
    if open_value:
        risk_percent = (uncertainty / open_value * Decimal("100")).quantize(
            MONEY_QUANTUM,
            rounding=ROUND_HALF_UP,
        )

    return DashboardSummaryResponse(
        total_customers=total_customers,
        open_deals_value=_money(aggregate.open_deals_value),
        expected_revenue=expected_revenue,
        win_rate=win_rate,
        open_deals_count=int(aggregate.open_deals_count or 0),
        won_deals_count=won_count,
        lost_deals_count=lost_count,
        deals_by_status=status_counts,
        pipeline_value_by_status=status_values,
        expected_revenue_by_status=expected_values,
        forecast=DashboardForecastResponse(
            expected_revenue=expected_revenue,
            conservative_revenue=conservative_revenue,
            optimistic_revenue=optimistic_revenue,
            uncertainty=uncertainty,
            risk_percent=min(risk_percent, Decimal("100.00")),
            confidence_level=95,
        ),
        analytics=_dashboard_analytics(db=db, current_user=current_user, dashboard_owner_id=dashboard_owner_id),
    )
