"""菜单对应的业务表。已有库只补缺表，不重建设备告警表。"""

from alembic import op

revision = "20261202_0002"
down_revision = "20261202_0001"
branch_labels = None
depends_on = None

NEW_TABLES = (
    "production_lines",
    "equipment",
    "equipment_channels",
    "runtime_daily",
    "repair_orders",
    "inspection_records",
    "inspection_items",
    "maintenance_plans",
    "maintenance_orders",
    "spare_parts",
    "spare_issues",
    "production_orders",
    "downtime_records",
    "downtime_line_impacts",
    "quality_holds",
    "shift_handovers",
    "shift_handover_items",
    "knowledge_cases",
)


def upgrade():
    from sqlalchemy import inspect

    from app.infrastructure.models import Base

    bind = op.get_bind()
    existing = set(inspect(bind).get_table_names())
    for table in Base.metadata.sorted_tables:
        if table.name in NEW_TABLES and table.name not in existing:
            table.create(bind=bind, checkfirst=True)


def downgrade():
    for name in reversed(NEW_TABLES):
        op.drop_table(name)
