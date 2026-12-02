"""知识资料增加审核状态。已有行保持可检索，新写入由应用标成待审核。"""

import sqlalchemy as sa
from alembic import op

revision = "20261202_0003"
down_revision = "20261202_0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "knowledge_passages",
        sa.Column("status", sa.String(length=30), nullable=False, server_default="accepted"),
    )
    op.create_check_constraint(
        "ck_knowledge_status",
        "knowledge_passages",
        "status IN ('pending_review', 'accepted', 'withdrawn')",
    )


def downgrade():
    op.drop_constraint("ck_knowledge_status", "knowledge_passages", type_="check")
    op.drop_column("knowledge_passages", "status")
