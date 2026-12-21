"""add deal stage history for dashboard analytics

The history table makes stage conversion and average time-on-stage
calculations deterministic instead of inferring them from the current deal.
"""

import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c4f1e8a6b2d9"
down_revision: Union[str, Sequence[str], None] = "b7a1c4d9e2f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


DEAL_STATUS_VALUES = ("New", "Qualified", "Proposal", "Negotiation", "Won", "Lost")


def upgrade() -> None:
    bind = op.get_bind()
    deal_status = postgresql.ENUM(*DEAL_STATUS_VALUES, name="deal_status", create_type=False)
    inspector = sa.inspect(bind)

    if not inspector.has_table("deal_stage_history"):
        op.create_table(
            "deal_stage_history",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("deal_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("status", deal_status, nullable=False),
            sa.Column("entered_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["deal_id"], ["deals.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )

    existing_indexes = {index["name"] for index in sa.inspect(bind).get_indexes("deal_stage_history")}
    for name, columns in {
        "ix_deal_stage_history_deal_id_entered_at": ["deal_id", "entered_at"],
        "ix_deal_stage_history_status": ["status"],
    }.items():
        if name not in existing_indexes:
            op.create_index(name, "deal_stage_history", columns, unique=False)

    # Existing installations have no transition history. Seed one current-stage
    # record per active deal so duration/risk analytics remain useful immediately.
    rows = bind.execute(
        sa.text(
            "SELECT d.id, d.status, d.created_at "
            "FROM deals d "
            "WHERE d.deleted_at IS NULL "
            "AND NOT EXISTS (SELECT 1 FROM deal_stage_history h WHERE h.deal_id = d.id)"
        )
    ).mappings().all()
    if rows:
        op.bulk_insert(
            sa.table(
                "deal_stage_history",
                sa.column("id", postgresql.UUID(as_uuid=True)),
                sa.column("deal_id", postgresql.UUID(as_uuid=True)),
                sa.column("status", deal_status),
                sa.column("entered_at", sa.DateTime(timezone=True)),
            ),
            [
                {
                    "id": uuid.uuid4(),
                    "deal_id": row["id"],
                    "status": row["status"],
                    "entered_at": row["created_at"],
                }
                for row in rows
            ],
        )


def downgrade() -> None:
    op.drop_index("ix_deal_stage_history_status", table_name="deal_stage_history")
    op.drop_index("ix_deal_stage_history_deal_id_entered_at", table_name="deal_stage_history")
    op.drop_table("deal_stage_history")
