"""初始业务表。列和约束写死在这一版，不跟随后来的模型。"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261202_0001"
down_revision = None
branch_labels = None
depends_on = None

JSON = postgresql.JSONB(astext_type=sa.Text())
TS = sa.DateTime(timezone=True)


def upgrade():
    op.create_table(
        "alert_rules",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("plant_id", sa.String(80), nullable=False),
        sa.Column("product_key", sa.String(80), nullable=False),
        sa.Column("device_id", sa.String(100), nullable=True),
        sa.Column("channel", sa.String(80), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False),
        sa.Column("definition", JSON, nullable=False),
    )
    op.create_index("ix_alert_rules_plant_id", "alert_rules", ["plant_id"])
    op.create_index("ix_alert_rules_product_key", "alert_rules", ["product_key"])
    op.create_index("ix_alert_rules_device_id", "alert_rules", ["device_id"])
    op.create_index("ix_alert_rules_channel", "alert_rules", ["channel"])

    op.create_table(
        "rule_audits",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("rule_id", sa.Uuid(), sa.ForeignKey("alert_rules.id"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("actor", sa.String(80), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("definition", JSON, nullable=False),
        sa.Column("created_at", TS, nullable=False),
    )
    op.create_index("ix_rule_audits_rule_id", "rule_audits", ["rule_id"])

    op.create_table(
        "telemetry_receipts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("plant_id", sa.String(80), nullable=False),
        sa.Column("device_id", sa.String(100), nullable=False),
        sa.Column("channel", sa.String(80), nullable=False),
        sa.Column("sample_id", sa.String(160), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(40), nullable=False),
        sa.Column("source_time", TS, nullable=False),
        sa.Column("quality", sa.String(40), nullable=False),
        sa.Column("disposition", sa.String(30), nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.UniqueConstraint("device_id", "channel", "sample_id", name="uq_sample_once"),
    )
    op.create_index("ix_telemetry_receipts_device_id", "telemetry_receipts", ["device_id"])
    op.create_index("ix_telemetry_receipts_source_time", "telemetry_receipts", ["source_time"])

    op.create_table(
        "monitoring_states",
        sa.Column("state_key", sa.String(220), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("payload", JSON, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
    )

    op.create_table(
        "alert_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("event_key", sa.String(220), nullable=False),
        sa.Column("plant_id", sa.String(80), nullable=False),
        sa.Column("device_id", sa.String(100), nullable=False),
        sa.Column("channel", sa.String(80), nullable=False),
        sa.Column("rule_id", sa.Uuid(), sa.ForeignKey("alert_rules.id"), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("evidence", JSON, nullable=False),
        sa.Column("source_time", TS, nullable=False),
        sa.Column("recovered_at", TS, nullable=True),
        sa.Column("closed_at", TS, nullable=True),
        sa.Column("assignee", sa.String(80), nullable=True),
        sa.UniqueConstraint("event_key", name="uq_alert_events_event_key"),
    )
    op.create_index("ix_alert_events_plant_id", "alert_events", ["plant_id"])
    op.create_index("ix_alert_events_device_id", "alert_events", ["device_id"])
    op.create_index("ix_alert_events_status", "alert_events", ["status"])
    op.create_index(
        "uq_active_alert_channel",
        "alert_events",
        ["device_id", "channel"],
        unique=True,
        postgresql_where=sa.text("status IN ('OPEN', 'ACKNOWLEDGED', 'IN_PROGRESS')"),
    )

    op.create_table(
        "outbox_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("event_key", sa.String(220), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("reference_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("available_at", TS, nullable=False),
        sa.Column("lease_token", sa.Uuid(), nullable=True),
        sa.Column("lease_until", TS, nullable=True),
        sa.Column("published_at", TS, nullable=True),
        sa.Column("last_error", sa.Text(), nullable=False),
        sa.Column("payload", JSON, nullable=False),
        sa.UniqueConstraint("event_key", name="uq_outbox_events_event_key"),
    )
    op.create_index("ix_outbox_events_reference_id", "outbox_events", ["reference_id"])
    op.create_index("ix_outbox_events_status", "outbox_events", ["status"])

    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("delivery_key", sa.String(220), nullable=False),
        sa.Column("event_id", sa.Uuid(), sa.ForeignKey("alert_events.id"), nullable=False),
        sa.Column("post", sa.String(80), nullable=False),
        sa.Column("channel", sa.String(40), nullable=False),
        sa.Column("address", sa.String(160), nullable=False),
        sa.Column("request_id", sa.String(220), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("lease_token", sa.Uuid(), nullable=True),
        sa.Column("receipt", JSON, nullable=False),
        sa.UniqueConstraint("delivery_key", name="uq_notification_deliveries_delivery_key"),
        sa.UniqueConstraint("request_id", name="uq_notification_deliveries_request_id"),
    )
    op.create_index("ix_notification_deliveries_event_id", "notification_deliveries", ["event_id"])

    op.create_table(
        "analysis_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("request_key", sa.String(220), nullable=False),
        sa.Column("event_id", sa.Uuid(), sa.ForeignKey("alert_events.id"), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("lease_token", sa.Uuid(), nullable=True),
        sa.Column("lease_until", TS, nullable=True),
        sa.Column("result", JSON, nullable=False),
        sa.UniqueConstraint("request_key", name="uq_analysis_runs_request_key"),
    )
    op.create_index("ix_analysis_runs_event_id", "analysis_runs", ["event_id"])
    op.create_index("ix_analysis_runs_status", "analysis_runs", ["status"])

    op.create_table(
        "analysis_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("analysis_runs.id"), nullable=False),
        sa.Column("event_id", sa.Uuid(), sa.ForeignKey("alert_events.id"), nullable=False),
        sa.Column("content", JSON, nullable=False),
        sa.UniqueConstraint("run_id", name="uq_analysis_reports_run_id"),
    )
    op.create_index("ix_analysis_reports_event_id", "analysis_reports", ["event_id"])

    op.create_table(
        "processing_records",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("event_id", sa.Uuid(), sa.ForeignKey("alert_events.id"), nullable=False),
        sa.Column("event_version", sa.Integer(), nullable=False),
        sa.Column("actor", sa.String(80), nullable=False),
        sa.Column("role", sa.String(40), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("evidence_refs", JSON, nullable=False),
        sa.Column("created_at", TS, nullable=False),
    )
    op.create_index("ix_processing_records_event_id", "processing_records", ["event_id"])

    op.create_table(
        "knowledge_passages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("model_key", sa.String(80), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("source", sa.String(160), nullable=False),
        sa.Column("revision", sa.String(40), nullable=False),
        sa.Column("actor", sa.String(80), nullable=False),
    )
    op.create_index("ix_knowledge_passages_model_key", "knowledge_passages", ["model_key"])


def downgrade():
    for name in (
        "knowledge_passages",
        "processing_records",
        "analysis_reports",
        "analysis_runs",
        "notification_deliveries",
        "outbox_events",
        "alert_events",
        "monitoring_states",
        "telemetry_receipts",
        "rule_audits",
        "alert_rules",
    ):
        op.drop_table(name)
