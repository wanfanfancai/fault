"""初始业务表。结构以模型为准，避免手写字段和模型分叉。"""

from alembic import op

revision = "20261202_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    from app.infrastructure.models import Base

    Base.metadata.create_all(bind=op.get_bind())


def downgrade():
    from app.infrastructure.models import Base

    Base.metadata.drop_all(bind=op.get_bind())
