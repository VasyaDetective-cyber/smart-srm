from datetime import date
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.core.auth import get_current_user
from src.crud import activity as crud_activity
from src.db.database import get_db
from src.models.models import ActivityType, User
from src.schemas.activity import ActivityCreate, ActivityResponse, ActivityUpdate


router = APIRouter(prefix="/activities", tags=["Activities"])


@router.post("/", response_model=ActivityResponse, status_code=status.HTTP_201_CREATED)
def create_activity(
    activity_in: ActivityCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return crud_activity.create_activity(db=db, activity_in=activity_in, current_user=current_user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/", response_model=List[ActivityResponse])
def read_activities(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, max_length=100),
    activity_type: Optional[ActivityType] = None,
    customer_id: Optional[UUID] = None,
    deal_id: Optional[UUID] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return crud_activity.get_activities(
        db=db,
        current_user=current_user,
        skip=skip,
        limit=limit,
        search=search,
        activity_type=activity_type,
        customer_id=customer_id,
        deal_id=deal_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/{activity_id}", response_model=ActivityResponse)
def read_activity(
    activity_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    activity = crud_activity.get_activity(db=db, activity_id=activity_id, current_user=current_user)
    if not activity:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    return activity


@router.patch("/{activity_id}", response_model=ActivityResponse)
def update_activity(
    activity_id: UUID,
    activity_in: ActivityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    activity = crud_activity.get_activity(db=db, activity_id=activity_id, current_user=current_user)
    if not activity:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    try:
        return crud_activity.update_activity(db=db, db_activity=activity, activity_in=activity_in, current_user=current_user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete("/{activity_id}", response_model=ActivityResponse)
def delete_activity(
    activity_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    activity = crud_activity.get_activity(db=db, activity_id=activity_id, current_user=current_user)
    if not activity:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    return crud_activity.delete_activity(db=db, db_activity=activity)
