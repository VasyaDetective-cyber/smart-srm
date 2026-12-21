import uuid
from enum import Enum as PyEnum
from sqlalchemy import Column, String, Text, DateTime, Date, Enum, ForeignKey, Integer, Numeric, CheckConstraint, Index, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from src.db.database import Base


class DealStatus(str, PyEnum):
    new = "New"
    qualified = "Qualified"
    proposal = "Proposal"
    negotiation = "Negotiation"
    won = "Won"
    lost = "Lost"


class ActivityType(str, PyEnum):
    call = "Call"
    meeting = "Meeting"
    email = "Email"
    note = "Note"

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(Enum('Manager', 'Admin', name='user_role'), nullable=False, default='Manager')
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    customers = relationship("Customer", back_populates="owner")
    deals = relationship("Deal", back_populates="owner")

class Customer(Base):
    __tablename__ = "customers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, index=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    industry = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=True)
    email = Column(String(255), nullable=True)
    address = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    owner = relationship("User", back_populates="customers")
    contacts = relationship("Contact", back_populates="customer")
    deals = relationship("Deal", back_populates="customer")
    activities = relationship("Activity", back_populates="customer")

class Contact(Base):
    __tablename__ = "contacts"
    __table_args__ = (
        Index(
            "uq_contact_customer_email_active",
            "customer_id",
            "email",
            unique=True,
            postgresql_where=text("deleted_at IS NULL")
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    title = Column(String(100), nullable=True)
    email = Column(String(255), nullable=True)
    phone = Column(String(20), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    customer = relationship("Customer", back_populates="contacts")

class Deal(Base):
    __tablename__ = "deals"
    __table_args__ = (
        CheckConstraint('amount > 0', name='check_amount_positive'),
        CheckConstraint('probability >= 0 AND probability <= 100', name='check_probability_range'),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    amount = Column(Numeric(15, 2), nullable=False)
    probability = Column(Integer, nullable=False)
    status = Column(
        Enum('New', 'Qualified', 'Proposal', 'Negotiation', 'Won', 'Lost', name='deal_status'), 
        nullable=False, 
        default='New',
        index=True
    )
    
    expected_close_date = Column(Date, nullable=False, index=True)
    closed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    customer = relationship("Customer", back_populates="deals")
    owner = relationship("User", back_populates="deals")
    activities = relationship("Activity", back_populates="deal")
    stage_history = relationship("DealStageHistory", back_populates="deal", cascade="all, delete-orphan")


class DealStageHistory(Base):
    __tablename__ = "deal_stage_history"
    __table_args__ = (
        Index("ix_deal_stage_history_deal_id_entered_at", "deal_id", "entered_at"),
        Index("ix_deal_stage_history_status", "status"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("deals.id", ondelete="CASCADE"), nullable=False)
    status = Column(
        Enum('New', 'Qualified', 'Proposal', 'Negotiation', 'Won', 'Lost', name='deal_status'),
        nullable=False,
    )
    entered_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    left_at = Column(DateTime(timezone=True), nullable=True)

    deal = relationship("Deal", back_populates="stage_history")

class Activity(Base):
    __tablename__ = "activities"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("deals.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    activity_type = Column(
        Enum('Call', 'Meeting', 'Email', 'Note', name='activity_type_enum'), 
        nullable=False,
        index=True
    )
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    scheduled_date = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    customer = relationship("Customer", back_populates="activities")
    deal = relationship("Deal", back_populates="activities")
