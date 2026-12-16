"""ensure activities schema exists

This migration is intentionally idempotent. Some installations already have
the activities table from the initial schema, while others reached the empty
deals/activities revision without creating it.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "b7a1c4d9e2f1"
down_revision: Union[str, Sequence[str], None] = "9e2d78c6f26a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


ACTIVITY_TYPE_VALUES = ("Call", "Meeting", "Email", "Note")


def upgrade() -> None:
    bind = op.get_bind()
    activity_type = postgresql.ENUM(
        *ACTIVITY_TYPE_VALUES,
        name="activity_type_enum",
        create_type=False,
    )
    activity_type.create(bind, checkfirst=True)

    inspector = sa.inspect(bind)
    if not inspector.has_table("activities"):
        op.create_table(
            "activities",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("deal_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("activity_type", activity_type, nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("scheduled_date", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["deal_id"], ["deals.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )

    existing_indexes = {index["name"] for index in sa.inspect(bind).get_indexes("activities")}
    indexes = {
        "ix_activities_activity_type": ["activity_type"],
        "ix_activities_created_by_id": ["created_by_id"],
        "ix_activities_customer_id": ["customer_id"],
        "ix_activities_deal_id": ["deal_id"],
    }
    for name, columns in indexes.items():
        if name not in existing_indexes:
            op.create_index(name, "activities", columns, unique=False)


def downgrade() -> None:
    # The migration may have found a schema created by an earlier revision.
    # Do not drop shared production data during downgrade.
    pass
