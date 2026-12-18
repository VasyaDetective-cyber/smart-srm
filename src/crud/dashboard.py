from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from uuid import UUID

from sqlalchemy import case, cast, func, select
from sqlalchemy.orm import Session
from sqlalchemy.types import Numeric

from src.models.models import Customer, Deal, DealStatus, User
from src.schemas.dashboard import DashboardSummaryResponse


MONEY_QUANTUM = Decimal("0.01")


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
        select(Deal.status, func.count(Deal.id))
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
    for status, count in db.execute(status_query).all():
        status_counts[status] = int(count)

    won_count = int(aggregate.won_deals_count or 0)
    lost_count = int(aggregate.lost_deals_count or 0)
    closed_count = won_count + lost_count
    win_rate = None
    if closed_count:
        win_rate = (Decimal(won_count) / Decimal(closed_count) * Decimal("100")).quantize(
            MONEY_QUANTUM,
            rounding=ROUND_HALF_UP,
        )

    return DashboardSummaryResponse(
        total_customers=total_customers,
        open_deals_value=_money(aggregate.open_deals_value),
        expected_revenue=_money(aggregate.expected_revenue),
        win_rate=win_rate,
        open_deals_count=int(aggregate.open_deals_count or 0),
        won_deals_count=won_count,
        lost_deals_count=lost_count,
        deals_by_status=status_counts,
    )
