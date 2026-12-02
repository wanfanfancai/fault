from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.domain.contracts import TelemetryPoint
from app.infrastructure.messaging.contracts import OutboxMessage, TaskKind
from app.infrastructure.messaging.publisher import CeleryTaskPublisher
from app.main import create_app
from app.modules.analysis.workflow import build_analysis_graph

client = TestClient(create_app())


def test_live_is_not_production_readiness(monkeypatch):
    monkeypatch.setattr(
        "app.api.routes.probe_storage",
        lambda: (_ for _ in ()).throw(RuntimeError("数据库不可用")),
    )
    assert client.get("/api/v1/health/live").status_code == 200
    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 503
    assert ready.json()["detail"]["code"] == "STORAGE_UNAVAILABLE"


@pytest.mark.parametrize(
    "path", ["/api/v1/alert-rules", "/api/v1/alerts", "/api/v1/analysis-reports"]
)
def test_business_reads_do_not_fabricate_records(path, monkeypatch):
    monkeypatch.delenv("MES_ACTORS", raising=False)
    from app.core.config import get_settings

    get_settings.cache_clear()
    response = client.get(path)
    assert response.status_code == 401
    assert response.json()["code"] == "ACTORS_UNCONFIGURED"
    assert "items" not in response.json()


def test_telemetry_requires_unit_quality_and_aware_source_time():
    body = {
        "sample_id": "p1",
        "plant_id": "plant",
        "device_id": "dev",
        "channel": "temperature",
        "value": 80,
        "unit": "C",
        "source_time": "2026-12-02T00:00:00",
        "quality": "GOOD",
    }
    with pytest.raises(ValidationError):
        TelemetryPoint(**body)
    body["source_time"] = "2026-12-02T00:00:00Z"
    del body["quality"]
    with pytest.raises(ValidationError):
        TelemetryPoint(**body)


@pytest.mark.parametrize(
    "kind,name,queue,key",
    [
        (
            TaskKind.NOTIFY,
            "insight.notifications.deliver",
            "notifications",
            "delivery_id",
        ),
        (TaskKind.AGENT_ANALYSIS, "insight.analysis.run", "analysis", "run_id"),
    ],
)
def test_outbox_routes_small_references_to_isolated_workers(kind, name, queue, key):
    broker = Mock()
    message = OutboxMessage(outbox_id=uuid4(), kind=kind, reference_id=uuid4())
    CeleryTaskPublisher(broker).publish(message)
    broker.send_task.assert_called_once_with(
        name,
        kwargs={key: str(message.reference_id)},
        queue=queue,
        task_id=str(message.outbox_id),
    )


def test_graph_does_not_fabricate_analysis_without_a_bound_run():
    state = build_analysis_graph().invoke({"run_id": str(uuid4())})
    assert state.get("report_payload") is None
    assert not state.get("hypotheses")
    assert state.get("error")
