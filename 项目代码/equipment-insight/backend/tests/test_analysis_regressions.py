"""本轮新增回归用例，尚未执行；不访问外部网络或 RabbitMQ。"""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.core.errors import Conflict, RetryableDependencyError
from app.domain.contracts import (
    AlertRuleDraft,
    AnalysisRequest,
    AnalysisResult,
    EvidenceRef,
    Hypothesis,
    TelemetryPoint,
)
from app.infrastructure.models import (
    AlertEventRow,
    AlertRuleRow,
    AnalysisReportRow,
    AnalysisRunRow,
    Base,
)
from app.infrastructure.telemetry import _parse_annotated_csv
from app.modules.analysis.service import AnalysisService
from app.modules.analysis.workflow import validate_analysis

NOW = datetime(2026, 12, 2, 1, 0, tzinfo=UTC)


def result(event_id, reference="trigger", source="trigger"):
    return AnalysisResult(
        event_id=event_id,
        hypotheses=[
            Hypothesis(
                cause="需要核实温度趋势",
                supporting=[EvidenceRef(source=source, reference=reference)],
            )
        ],
        suggestions=["核对测点与实际工况"],
        uncertainties=["尚未现场确认"],
    )


def test_source_label_cannot_hide_an_unknown_reference():
    event_id = uuid4()
    errors = validate_analysis(
        result(event_id, "invented", "trigger"),
        {
            "event_id": str(event_id),
            "trigger": {"reference": "trigger"},
            "history": [],
            "passages": [],
        },
    )
    assert any("引用不在本次证据内" in error for error in errors)


def test_result_must_belong_to_the_bound_event():
    errors = validate_analysis(
        result(uuid4()),
        {
            "event_id": str(uuid4()),
            "trigger": {"reference": "trigger"},
            "history": [],
            "passages": [],
        },
    )
    assert any("事件编号" in error for error in errors)


def test_annotated_csv_handles_quotes_and_changed_table_headers():
    body = '#group,false,false\n_time,_field,_value,device_id,unit,quality,plant_id\n2026-12-02T01:00:00Z,temperature,88,dev-1,"deg,C",GOOD,p1\n\n_value,quality,device_id,_field,_time,plant_id,unit\n90,GOOD,dev-1,temperature,2026-12-02T01:00:01Z,p1,C\n'
    points = _parse_annotated_csv(body, "dev-1")
    assert [point.value for point in points] == [88, 90]
    assert points[0].unit == "deg,C"


def test_missing_history_quality_is_not_invented_as_good():
    points = _parse_annotated_csv(
        "_time,_field,_value\n2026-12-02T01:00:00Z,temperature,88\n", "dev-1"
    )
    assert points[0].quality == "UNKNOWN"
    assert points[0].unit == "UNKNOWN"


@pytest.fixture
def context():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)
    with factory() as session:
        draft = AlertRuleDraft(
            name="温度",
            plant_id="p1",
            product_key="motor",
            device_id="dev-1",
            channel="temperature",
            operator=">=",
            threshold=80,
            duration_count=1,
            silence_seconds=0,
        )
        rule = AlertRuleRow(
            name=draft.name,
            plant_id=draft.plant_id,
            product_key=draft.product_key,
            device_id=draft.device_id,
            channel=draft.channel,
            version=1,
            enabled=True,
            archived=False,
            definition=draft.model_dump(mode="json"),
        )
        session.add(rule)
        session.flush()
        event = AlertEventRow(
            event_key=str(uuid4()),
            plant_id="p1",
            device_id="dev-1",
            channel="temperature",
            rule_id=rule.id,
            status="OPEN",
            version=1,
            source_time=NOW,
            evidence={
                "rule": draft.model_dump(mode="json"),
                "trigger": {"value": 88, "unit": "C"},
            },
        )
        session.add(event)
        session.flush()
        run = AnalysisRunRow(
            request_key=str(uuid4()), event_id=event.id, status="QUEUED", result={}
        )
        session.add(run)
        session.commit()
        yield session, factory, event, run
    engine.dispose()


class NoKnowledge:
    def search(self, session, model, symptoms):
        return []


def test_external_history_and_model_run_without_an_open_transaction(context):
    session, factory, event, run = context

    class History:
        def query_window(self, device_id, start, end):
            assert not session.in_transaction()
            return [
                TelemetryPoint(
                    sample_id="h1",
                    plant_id="p1",
                    device_id=device_id,
                    channel="temperature",
                    value=88,
                    unit="C",
                    source_time=NOW,
                    quality="GOOD",
                )
            ]

    class Model:
        def analyze(self, evidence, passages):
            assert not session.in_transaction()
            return result(event.id)

    state = AnalysisService(History(), Model(), NoKnowledge()).run(session, run.id, NOW)
    assert state["status"] == "REPORT_READY"
    assert session.scalar(select(func.count()).select_from(AnalysisReportRow)) == 1


def test_retryable_history_failure_is_recorded_and_has_a_finite_budget(context):
    session, factory, event, run = context

    class History:
        def query_window(self, *args):
            raise RetryableDependencyError("temporary")

    service = AnalysisService(history=History(), knowledge=NoKnowledge())
    for _ in range(3):
        with pytest.raises(RetryableDependencyError):
            service.run(session, run.id, NOW)
        current = session.get(AnalysisRunRow, run.id, populate_existing=True)
        assert current.status == "RETRY_WAIT"
        assert current.lease_token is None
    assert service.run(session, run.id, NOW)["status"] == "FAILED"


def test_manual_request_key_cannot_be_reused_for_another_event(context):
    session, factory, event, run = context
    second = AlertEventRow(
        event_key=str(uuid4()),
        plant_id="p1",
        device_id="dev-2",
        channel="temperature",
        rule_id=event.rule_id,
        status="OPEN",
        version=1,
        source_time=NOW,
        evidence=event.evidence,
    )
    session.add(second)
    session.commit()
    service = AnalysisService(knowledge=NoKnowledge())
    key = uuid4()
    body = AnalysisRequest(expected_version=1, request_key=key, note="复评")
    first = service.request(session, event.id, body, NOW)
    session.commit()
    assert service.request(session, event.id, body, NOW).id == first.id
    with pytest.raises(Conflict):
        service.request(session, second.id, body, NOW)


def test_manual_request_key_cannot_change_its_original_payload(context):
    session, factory, event, run = context
    key = uuid4()
    service = AnalysisService(knowledge=NoKnowledge())
    service.request(
        session,
        event.id,
        AnalysisRequest(expected_version=1, request_key=key, note="首次"),
        NOW,
    )
    session.commit()
    with pytest.raises(Conflict):
        service.request(
            session,
            event.id,
            AnalysisRequest(expected_version=1, request_key=key, note="改内容"),
            NOW,
        )
