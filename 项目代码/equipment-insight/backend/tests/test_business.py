from datetime import UTC, datetime, timedelta
from urllib.parse import quote
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.errors import Conflict
from app.domain.contracts import (
    AlertRuleDraft,
    AnalysisResult,
    EvidenceRef,
    Hypothesis,
    TelemetryPoint,
)
from app.infrastructure.database import reset_engine_cache
from app.infrastructure.models import (
    AlertEventRow,
    AnalysisReportRow,
    AnalysisRunRow,
    Base,
    MonitoringStateRow,
    OutboxEventRow,
)
from app.main import create_app
from app.modules.analysis.service import AnalysisService
from app.modules.monitoring.engine import CompiledRule, MonitorState, evaluate
from app.modules.monitoring.pipeline import _save_state, accept_point
from app.workers.outbox import dispatch_available

NOW = datetime(2026, 12, 2, 1, 0, tzinfo=UTC)
ACTOR = {"X-Actor": quote("赵班")}
TECHNICIAN = {"X-Actor": quote("张工")}
INGEST = {"X-Ingest-Token": "test-token"}


def draft(**kwargs) -> AlertRuleDraft:
    body = {
        "name": "温度高",
        "plant_id": "plant-1",
        "product_key": "motor",
        "device_id": "MOTOR-001",
        "channel": "temperature",
        "operator": ">=",
        "threshold": 80,
        "duration_count": 2,
        "silence_seconds": 3600,
        "recipients": [{"post": "机加班长", "channel": "inbox", "address": "赵班"}],
    }
    body.update(kwargs)
    return AlertRuleDraft.model_validate(body)


def point(sample_id, value, minute=0, second=0, quality="GOOD", when=None):
    source = when or (NOW + timedelta(minutes=minute, seconds=second))
    return {
        "sample_id": sample_id,
        "plant_id": "plant-1",
        "device_id": "MOTOR-001",
        "channel": "temperature",
        "value": value,
        "unit": "C",
        "source_time": source.isoformat(),
        "quality": quality,
    }


class FakeHistory:
    def query_window(self, device_id, start, end):
        return [
            TelemetryPoint(
                sample_id="history-1",
                plant_id="plant-1",
                device_id=device_id,
                channel="temperature",
                value=88,
                unit="C",
                source_time=NOW,
                quality="GOOD",
            )
        ]


class FakeModel:
    def analyze(self, evidence, passages):
        return AnalysisResult(
            event_id=evidence["event_id"],
            hypotheses=[
                Hypothesis(
                    cause="温度连续高于阈值",
                    supporting=[EvidenceRef(source="trigger", reference="trigger")],
                )
            ],
            suggestions=["核对该通道近期趋势"],
            uncertainties=["窗口以外的原因未知"],
        )


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("MES_INGEST_TOKEN", "test-token")
    monkeypatch.setenv("MES_ACTORS", "赵班:supervisor,张工:technician")
    get_settings.cache_clear()
    reset_engine_cache()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)

    def override_session():
        session = factory()
        try:
            yield session
            if session.in_transaction():
                session.commit()
        except Exception:
            if session.in_transaction():
                session.rollback()
            raise
        finally:
            session.close()

    application = create_app()
    from app.api.deps import get_session

    application.dependency_overrides[get_session] = override_session
    with TestClient(application) as client:
        yield client, factory
    get_settings.cache_clear()
    reset_engine_cache()


def test_specific_rule_overrides_generic_and_duration_is_sample_count():
    generic = CompiledRule(id=uuid4(), draft=draft(device_id=None, threshold=50, duration_count=1))
    specific = CompiledRule(id=uuid4(), draft=draft(threshold=80, duration_count=2))
    sample = TelemetryPoint.model_validate(point("s", 60))
    decision = evaluate(sample, [generic, specific], MonitorState(), NOW)
    assert decision.action == "cleared"
    counted = evaluate(TelemetryPoint.model_validate(point("s2", 90)), [specific], MonitorState(), NOW)
    assert counted.action == "counting"
    assert counted.state.count == 1


def test_cross_midnight_window_pauses_without_clearing_count():
    rule = CompiledRule(
        id=uuid4(),
        draft=draft(duration_count=1, effective_start="22:00:00", effective_end="06:00:00"),
    )
    night = TelemetryPoint.model_validate(point("n", 90, when=datetime(2026, 12, 2, 23, 0, tzinfo=UTC)))
    opened = evaluate(night, [rule], MonitorState(), NOW)
    assert opened.action == "open"
    noon = TelemetryPoint.model_validate(point("d", 10, when=datetime(2026, 12, 2, 12, 0, tzinfo=UTC)))
    paused = evaluate(noon, [rule], MonitorState(count=1), NOW)
    assert paused.action == "paused"
    assert paused.state.count == 1


def test_duplicate_late_and_bad_quality_do_not_open_twice(api):
    client, factory = api
    created = client.post("/api/v1/alert-rules", headers=ACTOR, json=draft(duration_count=2).model_dump(mode="json"))
    assert created.status_code == 200
    assert client.post("/api/v1/telemetry", headers=INGEST, json=point("a", 90, 1)).json()["action"] == "counting"
    opened = client.post("/api/v1/telemetry", headers=INGEST, json=point("b", 91, 2)).json()
    assert opened["action"] == "open"
    again = client.post("/api/v1/telemetry", headers=INGEST, json=point("b", 99, 3)).json()
    assert again["action"] == "duplicate"
    assert client.post("/api/v1/telemetry", headers=INGEST, json=point("c", 99, 0)).json()["action"] == "late"
    assert client.post("/api/v1/telemetry", headers=INGEST, json=point("d", 99, 4, quality="BAD")).json()["action"] == "rejected"
    held = client.post("/api/v1/telemetry", headers=INGEST, json=point("e", 92, 5)).json()
    assert held["action"] == "ongoing"
    assert held["event_id"] == opened["event_id"]
    session = factory()
    assert session.scalar(select(func.count()).select_from(AlertEventRow)) == 1
    assert session.scalar(select(func.count()).select_from(AnalysisRunRow)) == 1
    session.close()


def test_upgrade_notifies_again_without_a_second_analysis(api):
    client, factory = api
    mild = draft(name="警告", threshold=80, duration_count=1)
    severe = draft(name="严重", threshold=100, duration_count=1, silence_seconds=0)
    assert client.post("/api/v1/alert-rules", headers=ACTOR, json=mild.model_dump(mode="json")).status_code == 200
    assert client.post("/api/v1/alert-rules", headers=ACTOR, json=severe.model_dump(mode="json")).status_code == 200
    first = client.post("/api/v1/telemetry", headers=INGEST, json=point("m", 85, 1)).json()
    assert first["action"] == "open"
    second = client.post("/api/v1/telemetry", headers=INGEST, json=point("s", 110, 2)).json()
    assert second["action"] == "upgrade"
    assert second["event_id"] == first["event_id"]
    session = factory()
    assert session.scalar(select(func.count()).select_from(AnalysisRunRow)) == 1
    notices = client.get(f"/api/v1/alerts/{first['event_id']}/notifications", headers=ACTOR).json()["items"]
    assert len(notices) == 2
    session.close()


def test_outbox_publish_failure_keeps_the_alert(api):
    client, factory = api
    client.post("/api/v1/alert-rules", headers=ACTOR, json=draft(duration_count=1).model_dump(mode="json"))
    opened = client.post("/api/v1/telemetry", headers=INGEST, json=point("o", 90, 1)).json()
    session = factory()

    class Broken:
        def publish(self, message):
            raise ConnectionError("broker down")

    moment = datetime.now(UTC) + timedelta(seconds=1)
    assert dispatch_available(session, Broken(), moment) == 0
    session.commit()
    row = session.scalar(select(OutboxEventRow))
    assert row.status == "PENDING"
    event = session.get(AlertEventRow, UUID(opened["event_id"]))
    assert event.status == "OPEN"
    row.attempts = 4
    session.commit()
    assert dispatch_available(session, Broken(), moment + timedelta(minutes=5)) == 0
    session.commit()
    assert session.get(OutboxEventRow, row.id).status == "FAILED"
    assert session.get(AlertEventRow, event.id).status == "OPEN"
    session.close()


def test_republish_does_not_repeat_inbox_delivery(api):
    client, factory = api
    client.post("/api/v1/alert-rules", headers=ACTOR, json=draft(duration_count=1).model_dump(mode="json"))
    opened = client.post("/api/v1/telemetry", headers=INGEST, json=point("o", 90, 1)).json()
    session = factory()

    class Broker:
        def __init__(self):
            self.sent = []

        def publish(self, message):
            self.sent.append(message.outbox_id)

    broker = Broker()
    moment = datetime.now(UTC) + timedelta(seconds=1)
    assert dispatch_available(session, broker, moment) == 2
    session.commit()
    assert dispatch_available(session, broker, moment) == 0
    from app.modules.notifications.service import NotificationService

    delivery_id = session.scalar(
        select(OutboxEventRow.reference_id).where(OutboxEventRow.kind == "NOTIFY")
    )
    first = NotificationService().deliver(session, delivery_id)
    second = NotificationService().deliver(session, delivery_id)
    session.commit()
    assert first["status"] == "DELIVERED"
    assert second["idempotent"] is True
    detail = client.get(f"/api/v1/alerts/{opened['event_id']}", headers=ACTOR).json()
    assert detail["event"]["status"] == "OPEN"
    session.close()


def test_missing_history_does_not_invent_a_report_or_close_the_alert(api):
    client, factory = api
    client.post("/api/v1/alert-rules", headers=ACTOR, json=draft(duration_count=1).model_dump(mode="json"))
    opened = client.post("/api/v1/telemetry", headers=INGEST, json=point("o", 90, 1)).json()
    session = factory()
    run = session.scalar(select(AnalysisRunRow))
    result = AnalysisService().run(session, run.id, NOW)
    session.commit()
    assert result["status"] == "PENDING_REVIEW"
    assert session.scalar(select(func.count()).select_from(AnalysisReportRow)) == 0
    assert session.get(AlertEventRow, UUID(opened["event_id"])).status == "OPEN"
    session.close()


def test_validated_report_does_not_change_alert_status(api):
    client, factory = api
    client.post("/api/v1/alert-rules", headers=ACTOR, json=draft(duration_count=1).model_dump(mode="json"))
    opened = client.post("/api/v1/telemetry", headers=INGEST, json=point("o", 90, 1)).json()
    session = factory()
    run = session.scalar(select(AnalysisRunRow))
    result = AnalysisService(history=FakeHistory(), model=FakeModel()).run(session, run.id, NOW)
    session.commit()
    assert result["status"] == "REPORT_READY"
    assert session.get(AlertEventRow, UUID(opened["event_id"])).status == "OPEN"
    reports = client.get("/api/v1/analysis-reports", headers=ACTOR).json()
    assert reports["total"] == 1
    assert reports["items"][0]["content"]["closes_alert"] is False
    session.close()


def test_close_requires_feedback_and_new_recovered_samples(api):
    client, _factory = api
    client.post("/api/v1/alert-rules", headers=ACTOR, json=draft(duration_count=2).model_dump(mode="json"))
    client.post("/api/v1/telemetry", headers=INGEST, json=point("a", 90, 1))
    opened = client.post("/api/v1/telemetry", headers=INGEST, json=point("b", 91, 2)).json()
    event_id = opened["event_id"]
    version = client.get(f"/api/v1/alerts/{event_id}", headers=ACTOR).json()["event"]["version"]
    refused = client.post(
        f"/api/v1/alerts/{event_id}/close", headers=ACTOR, json={"expected_version": version, "note": ""}
    )
    assert refused.status_code == 409
    acknowledged = client.post(
        f"/api/v1/alerts/{event_id}/acknowledge", headers=ACTOR, json={"expected_version": version, "note": "接手"}
    ).json()
    progressed = client.post(
        f"/api/v1/alerts/{event_id}/feedback",
        headers=ACTOR,
        json={"expected_version": acknowledged["version"], "summary": "已现场检查冷却", "evidence_refs": []},
    ).json()
    too_soon = client.post(
        f"/api/v1/alerts/{event_id}/close",
        headers=ACTOR,
        json={"expected_version": progressed["version"], "note": ""},
    )
    assert too_soon.status_code == 409
    assert too_soon.json()["code"] == "NOT_RECOVERED"
    later = datetime.now(UTC) + timedelta(minutes=1)
    client.post("/api/v1/telemetry", headers=INGEST, json=point("g1", 20, when=later))
    client.post("/api/v1/telemetry", headers=INGEST, json=point("g2", 21, when=later + timedelta(seconds=30)))
    current = client.get(f"/api/v1/alerts/{event_id}", headers=ACTOR).json()["event"]["version"]
    closed = client.post(
        f"/api/v1/alerts/{event_id}/close", headers=ACTOR, json={"expected_version": current, "note": "确认恢复"}
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "CLOSED"


def test_alert_and_outbox_roll_back_together(api):
    _client, factory = api
    session = factory()
    from app.modules.alerting.service import AlertingService

    AlertingService().create_rule(session, draft(duration_count=1), "赵班")
    session.commit()
    accept_point(session, TelemetryPoint.model_validate(point("x", 90, 1)), NOW)
    assert session.scalar(select(func.count()).select_from(AlertEventRow)) == 1
    assert session.scalar(select(func.count()).select_from(OutboxEventRow)) == 2
    session.rollback()
    fresh = factory()
    assert fresh.scalar(select(func.count()).select_from(AlertEventRow)) == 0
    assert fresh.scalar(select(func.count()).select_from(OutboxEventRow)) == 0
    fresh.close()
    session.close()


def test_sms_channel_is_not_marked_delivered(api):
    client, factory = api
    body = draft(duration_count=1, recipients=[{"post": "机加班长", "channel": "sms", "address": "13800000000"}])
    client.post("/api/v1/alert-rules", headers=ACTOR, json=body.model_dump(mode="json"))
    opened = client.post("/api/v1/telemetry", headers=INGEST, json=point("o", 90, 1)).json()
    session = factory()
    from app.infrastructure.models import NotificationDeliveryRow
    from app.modules.notifications.service import NotificationService

    delivery = session.scalar(select(NotificationDeliveryRow))
    result = NotificationService().deliver(session, delivery.id)
    session.commit()
    assert result["status"] == "FAILED"
    assert delivery.receipt["reason"] == "CHANNEL_NOT_CONFIGURED"
    assert client.get(f"/api/v1/alerts/{opened['event_id']}", headers=ACTOR).json()["event"]["status"] == "OPEN"
    session.close()


def test_technician_cannot_change_rules_but_can_acknowledge(api):
    client, _factory = api
    denied = client.post(
        "/api/v1/alert-rules", headers=TECHNICIAN, json=draft(duration_count=1).model_dump(mode="json")
    )
    assert denied.status_code == 403
    assert denied.json()["code"] == "FORBIDDEN"
    created = client.post("/api/v1/alert-rules", headers=ACTOR, json=draft(duration_count=1).model_dump(mode="json"))
    assert created.status_code == 200
    opened = client.post("/api/v1/telemetry", headers=INGEST, json=point("role", 90, when=datetime.now(UTC))).json()
    version = client.get(f"/api/v1/alerts/{opened['event_id']}", headers=TECHNICIAN).json()["event"]["version"]
    acknowledged = client.post(
        f"/api/v1/alerts/{opened['event_id']}/acknowledge",
        headers=TECHNICIAN,
        json={"expected_version": version, "note": "接手"},
    )
    assert acknowledged.status_code == 200
    assert acknowledged.json()["status"] == "ACKNOWLEDGED"


def test_stale_monitoring_version_cannot_overwrite_the_count(api):
    _client, factory = api
    session = factory()
    key = "plant-1|MOTOR-001|temperature"
    _save_state(session, key, 0, MonitorState(count=1))
    session.commit()
    session.execute(
        MonitoringStateRow.__table__.update().where(MonitoringStateRow.state_key == key).values(version=2)
    )
    session.commit()
    with pytest.raises(Conflict):
        _save_state(session, key, 1, MonitorState(count=1))
    session.rollback()
    kept = session.get(MonitoringStateRow, key)
    assert kept.version == 2
    assert kept.payload["count"] == 1
    session.close()


def test_same_source_time_and_future_point_do_not_move_the_count(api):
    client, _factory = api
    client.post("/api/v1/alert-rules", headers=ACTOR, json=draft(duration_count=2).model_dump(mode="json"))
    when = datetime.now(UTC)
    assert client.post("/api/v1/telemetry", headers=INGEST, json=point("fresh", 90, when=when)).json()["action"] == "counting"
    assert client.post("/api/v1/telemetry", headers=INGEST, json=point("same", 95, when=when)).json()["action"] == "late"
    future = client.post(
        "/api/v1/telemetry",
        headers=INGEST,
        json=point("ahead", 99, when=when + timedelta(hours=2)),
    ).json()
    assert future["action"] == "future"
    nxt = client.post(
        "/api/v1/telemetry",
        headers=INGEST,
        json=point("next", 96, when=when + timedelta(seconds=1)),
    ).json()
    assert nxt["action"] == "open"


def test_second_dispatcher_cannot_take_a_claimed_outbox_row(api):
    client, factory = api
    client.post("/api/v1/alert-rules", headers=ACTOR, json=draft(duration_count=1).model_dump(mode="json"))
    client.post("/api/v1/telemetry", headers=INGEST, json=point("o", 90, when=datetime.now(UTC)))
    session = factory()
    from app.workers.outbox import _publish_one

    class Quiet:
        def publish(self, _message):
            return None

    seen = {}

    class Publishing:
        def publish(self, message):
            other = factory()
            row = other.get(OutboxEventRow, message.outbox_id)
            seen["status"] = row.status
            seen["again"] = _publish_one(other, row, Quiet(), datetime.now(UTC) + timedelta(seconds=1), 30)
            other.close()

    row = session.scalar(select(OutboxEventRow).where(OutboxEventRow.kind == "NOTIFY"))
    assert _publish_one(session, row, Publishing(), datetime.now(UTC) + timedelta(seconds=1), 30) is True
    assert seen["status"] == "PUBLISHING"
    assert seen["again"] is False
    session.close()


def test_rule_version_conflict_and_archive(api):
    client, _factory = api
    created = client.post("/api/v1/alert-rules", headers=ACTOR, json=draft().model_dump(mode="json")).json()
    stale = client.put(
        f"/api/v1/alert-rules/{created['id']}",
        headers=ACTOR,
        json={"expected_version": 2, "rule": draft(name="改名").model_dump(mode="json")},
    )
    assert stale.status_code == 409
    archived = client.delete(
        f"/api/v1/alert-rules/{created['id']}?expected_version={created['version']}", headers=ACTOR
    )
    assert archived.status_code == 200
    assert archived.json()["archived"] is True
    assert archived.json()["enabled"] is False


def test_warning_and_critical_keep_separate_counts():
    warning = CompiledRule(id=uuid4(), draft=draft(name="警告", threshold=80, duration_count=3))
    critical = CompiledRule(id=uuid4(), draft=draft(name="严重", threshold=100, duration_count=3))
    state = MonitorState()
    decision = None
    for index, value in enumerate((85, 85, 105), start=1):
        decision = evaluate(
            TelemetryPoint.model_validate(point(f"c{index}", value, index)),
            [warning, critical],
            state,
            NOW,
        )
        state = decision.state
    assert decision.action == "open"
    assert decision.rule.id == warning.id
    assert state.rule_counts[str(warning.id)] == 3
    assert state.rule_counts[str(critical.id)] == 1


def test_generic_rules_follow_the_equipment_model(api):
    client, factory = api
    from app.infrastructure.business_models import EquipmentRow, ProductionLineRow

    session = factory()
    line = ProductionLineRow(plant_id="plant-1", line_code="MACH", name="机加", line_kind="production")
    session.add(line)
    session.flush()
    session.add(
        EquipmentRow(
            plant_id="plant-1",
            device_id="MOTOR-001",
            name="电机",
            equipment_type="motor",
            line_id=line.id,
            model_key="motor",
        )
    )
    session.add(
        EquipmentRow(
            plant_id="plant-1",
            device_id="PUMP-001",
            name="泵",
            equipment_type="pump",
            line_id=line.id,
            model_key="pump",
        )
    )
    session.commit()
    session.close()
    motor = draft(device_id=None, product_key="motor", threshold=70, duration_count=1)
    pump = draft(name="泵温", device_id=None, product_key="pump", threshold=50, duration_count=1)
    assert client.post("/api/v1/alert-rules", headers=ACTOR, json=motor.model_dump(mode="json")).status_code == 200
    assert client.post("/api/v1/alert-rules", headers=ACTOR, json=pump.model_dump(mode="json")).status_code == 200
    below = point("low", 60, 1)
    assert client.post("/api/v1/telemetry", headers=INGEST, json=below).json()["action"] == "cleared"
    opened = client.post("/api/v1/telemetry", headers=INGEST, json=point("hot", 75, 2)).json()
    assert opened["action"] == "open"
    pump_body = point("pump", 55, 1)
    pump_body["device_id"] = "PUMP-001"
    pump_opened = client.post("/api/v1/telemetry", headers=INGEST, json=pump_body).json()
    assert pump_opened["action"] == "open"
    session = factory()
    motor_event = session.get(AlertEventRow, UUID(opened["event_id"]))
    pump_event = session.get(AlertEventRow, UUID(pump_opened["event_id"]))
    assert motor_event.evidence["rule"]["product_key"] == "motor"
    assert pump_event.evidence["rule"]["product_key"] == "pump"
    session.close()


def test_missing_equipment_does_not_use_a_generic_rule(api):
    client, _factory = api
    generic = draft(device_id=None, duration_count=1, threshold=70)
    assert client.post("/api/v1/alert-rules", headers=ACTOR, json=generic.model_dump(mode="json")).status_code == 200
    result = client.post("/api/v1/telemetry", headers=INGEST, json=point("x", 90, 1)).json()
    assert result["action"] == "no_rule"
    assert result["event_id"] is None


def test_unacknowledged_alert_escalates_once_without_new_points(api):
    client, factory = api
    from app.infrastructure.models import NotificationDeliveryRow
    from app.modules.handling.escalation import escalate_overdue

    body = draft(duration_count=1, acknowledge_seconds=60, escalation_post="动力站班长")
    assert client.post("/api/v1/alert-rules", headers=ACTOR, json=body.model_dump(mode="json")).status_code == 200
    opened = client.post("/api/v1/telemetry", headers=INGEST, json=point("e", 90, 1)).json()
    session = factory()
    event = session.get(AlertEventRow, UUID(opened["event_id"]))
    assert escalate_overdue(session, event.created_at + timedelta(seconds=30)) == 0
    assert escalate_overdue(session, event.created_at + timedelta(seconds=61)) == 1
    session.commit()
    assert escalate_overdue(session, event.created_at + timedelta(seconds=120)) == 0
    assert session.scalar(select(func.count()).select_from(NotificationDeliveryRow)) == 2
    assert session.get(AlertEventRow, event.id).status == "OPEN"
    session.close()
    current = client.get(f"/api/v1/alerts/{opened['event_id']}", headers=ACTOR).json()["event"]
    client.post(
        f"/api/v1/alerts/{opened['event_id']}/acknowledge",
        headers=ACTOR,
        json={"expected_version": current["version"], "note": "接手"},
    )
    session = factory()
    assert escalate_overdue(session, event.created_at + timedelta(seconds=180)) == 0
    assert session.scalar(select(func.count()).select_from(NotificationDeliveryRow)) == 2
    session.close()


def test_new_knowledge_is_hidden_until_accepted(api):
    client, _factory = api
    created = client.post(
        "/api/v1/knowledge",
        headers=ACTOR,
        json={
            "model_key": "motor",
            "title": "轴承温度",
            "body": "连续高温先核对冷却",
            "source": "维修记录",
            "revision": "1",
        },
    )
    assert created.status_code == 200
    assert created.json()["status"] == "pending_review"
    hidden = client.get("/api/v1/knowledge", headers=ACTOR, params={"model_key": "motor", "symptom": "高温"})
    assert hidden.json()["items"] == []
    accepted = client.post(f"/api/v1/knowledge/{created.json()['id']}/accept", headers=ACTOR)
    assert accepted.status_code == 200
    visible = client.get("/api/v1/knowledge", headers=ACTOR, params={"model_key": "motor", "symptom": "高温"})
    assert len(visible.json()["items"]) == 1
    withdrawn = client.post(f"/api/v1/knowledge/{created.json()['id']}/withdraw", headers=ACTOR)
    assert withdrawn.status_code == 200
    after = client.get("/api/v1/knowledge", headers=ACTOR, params={"model_key": "motor", "symptom": "高温"})
    assert after.json()["items"] == []
