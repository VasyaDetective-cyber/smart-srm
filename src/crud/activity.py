from datetime import date, datetime, time, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.models.models import Activity, ActivityType, Customer, Deal, User
from src.schemas.activity import ActivityCreate, ActivityUpdate


def _visible_customer_query(current_user: User):
    query = select(Customer).where(Customer.deleted_at.is_(None))
    if current_user.role != "Admin":
        query = query.where(Customer.owner_id == current_user.id)
    return query


def _validate_relations(db: Session, current_user: User, customer_id: UUID, deal_id: Optional[UUID]) -> None:
    customer = db.execute(_visible_customer_query(current_user).where(Customer.id == customer_id)).scalar_one_or_none()
    if not customer:
        raise ValueError("Customer not found or access denied")

    if deal_id is not None:
        deal_query = select(Deal).where(Deal.id == deal_id, Deal.deleted_at.is_(None))
        if current_user.role != "Admin":
            deal_query = deal_query.where(Deal.owner_id == current_user.id)
        deal = db.execute(deal_query).scalar_one_or_none()
        if not deal:
            raise ValueError("Deal not found or access denied")
        if deal.customer_id != customer_id:
            raise ValueError("Deal does not belong to the selected customer")


def get_activity(db: Session, activity_id: UUID, current_user: User) -> Optional[Activity]:
    query = (
        select(Activity)
        .join(Customer, Activity.customer_id == Customer.id)
        .where(Activity.id == activity_id, Activity.deleted_at.is_(None), Customer.deleted_at.is_(None))
    )
    if current_user.role != "Admin":
        query = query.where(Customer.owner_id == current_user.id)
    return db.execute(query).scalar_one_or_none()


def get_activities(
    db: Session,
    current_user: User,
    skip: int = 0,
    limit: int = 20,
    search: Optional[str] = None,
    activity_type: Optional[ActivityType] = None,
    customer_id: Optional[UUID] = None,
    deal_id: Optional[UUID] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> List[Activity]:
    query = (
        select(Activity)
        .join(Customer, Activity.customer_id == Customer.id)
        .where(Activity.deleted_at.is_(None), Customer.deleted_at.is_(None))
    )

    if current_user.role != "Admin":
        query = query.where(Customer.owner_id == current_user.id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(or_(Activity.title.ilike(term), Activity.description.ilike(term), Customer.name.ilike(term)))
    if activity_type:
        query = query.where(Activity.activity_type == activity_type)
    if customer_id:
        query = query.where(Activity.customer_id == customer_id)
    if deal_id:
        query = query.where(Activity.deal_id == deal_id)
    if date_from is not None:
        query = query.where(Activity.created_at >= datetime.combine(date_from, time.min, tzinfo=timezone.utc))
    if date_to is not None:
        query = query.where(Activity.created_at <= datetime.combine(date_to, time.max, tzinfo=timezone.utc))

    query = query.order_by(Activity.created_at.desc(), Activity.id).offset(skip).limit(limit)
    return db.execute(query).scalars().all()


def create_activity(db: Session, activity_in: ActivityCreate, current_user: User) -> Activity:
    _validate_relations(db, current_user, activity_in.customer_id, activity_in.deal_id)

    db_activity = Activity(
        customer_id=activity_in.customer_id,
        deal_id=activity_in.deal_id,
        created_by_id=current_user.id,
        activity_type=activity_in.activity_type,
        title=activity_in.title,
        description=activity_in.description,
        scheduled_date=activity_in.scheduled_date,
    )
    try:
        db.add(db_activity)
        db.commit()
        db.refresh(db_activity)
        return db_activity
    except SQLAlchemyError:
        db.rollback()
        raise


def update_activity(db: Session, db_activity: Activity, activity_in: ActivityUpdate, current_user: User) -> Activity:
    update_data = activity_in.model_dump(exclude_unset=True)
    if not update_data:
        raise ValueError("No fields provided for update")

    target_customer_id = update_data.get("customer_id", db_activity.customer_id)
    target_deal_id = update_data["deal_id"] if "deal_id" in update_data else db_activity.deal_id
    if "customer_id" in update_data or "deal_id" in update_data:
        _validate_relations(db, current_user, target_customer_id, target_deal_id)

    for field, value in update_data.items():
        setattr(db_activity, field, value)

    try:
        db.commit()
        db.refresh(db_activity)
        return db_activity
    except SQLAlchemyError:
        db.rollback()
        raise


def delete_activity(db: Session, db_activity: Activity) -> Activity:
    db_activity.deleted_at = datetime.now(timezone.utc)
    try:
        db.commit()
        db.refresh(db_activity)
        return db_activity
    except SQLAlchemyError:
        db.rollback()
        raise
