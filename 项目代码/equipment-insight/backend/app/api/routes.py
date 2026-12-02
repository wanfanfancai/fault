"""业务路由。未配置的外部依赖返回明确失败，不返回空的假成功。"""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import Actor, get_session, require_actor, require_ingest, require_roles
from app.domain.contracts import (
    AlertRuleDraft,
    AnalysisRequest,
    KnowledgeDraft,
    ProcessingFeedback,
    RuleUpdate,
    TelemetryPoint,
    VersionedCommand,
)
from app.infrastructure.database import get_sync_engine
from app.modules.alerting.service import AlertingService, rule_view
from app.modules.analysis.service import AnalysisService
from app.modules.handling.service import HandlingService
from app.modules.knowledge.service import KnowledgeService
from app.modules.monitoring.pipeline import accept_point
from app.modules.notifications.service import NotificationService

router = APIRouter(prefix="/api/v1")
supervisor = require_roles("supervisor")
handler = require_roles("supervisor", "technician")
rules = AlertingService()
handling = HandlingService()
analysis = AnalysisService()
knowledge = KnowledgeService()
notifications = NotificationService()


def probe_storage():
    with get_sync_engine().connect() as connection:
        connection.execute(text("SELECT 1"))


@router.get("/health/live", tags=["平台状态"])
def live():
    return {"status": "alive", "project": "equipment-insight", "stage": "business"}


@router.get("/health/ready", tags=["平台状态"])
def ready():
    try:
        probe_storage()
    except Exception as error:
        raise HTTPException(
            503,
            detail={"code": "STORAGE_UNAVAILABLE", "message": "数据库不可用，不能宣称已就绪"},
        ) from error
    return {
        "status": "ready",
        "auth": "development-header",
        "not_configured_until_present": ["iot-subscribe", "influx", "sms", "wecom"],
    }


@router.get("/platform/capabilities", tags=["平台状态"])
def capabilities():
    return {
        "stage": "business",
        "modules": [
            {"name": "telemetry", "label": "设备接入", "status": "http-ingest", "gap": "没有现场订阅消费者"},
            {"name": "monitoring", "label": "运行监测", "status": "implemented"},
            {"name": "alerting", "label": "告警中心", "status": "implemented"},
            {"name": "notifications", "label": "消息通知", "status": "inbox", "gap": "短信和企业消息未配置时记失败"},
            {"name": "analysis", "label": "智能研判", "status": "implemented", "gap": "没有历史窗口或模型时不写报告"},
            {"name": "knowledge", "label": "设备知识", "status": "review", "gap": "未审核或已撤回的资料不会进入分析"},
            {"name": "handling", "label": "处置跟踪", "status": "implemented"},
        ],
    }


@router.post("/telemetry", tags=["设备接入"])
def ingest(point: TelemetryPoint, _: bool = Depends(require_ingest), session: Session = Depends(get_session)):
    return accept_point(session, point, datetime.now(UTC))


@router.get("/alert-rules", tags=["报警规则管理"])
def list_rules(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _: Actor = Depends(require_actor),
    session: Session = Depends(get_session),
):
    return rules.list_rules(session, page, page_size)


@router.post("/alert-rules", tags=["报警规则管理"])
def create_rule(body: AlertRuleDraft, actor: Actor = Depends(supervisor), session: Session = Depends(get_session)):
    return rule_view(rules.create_rule(session, body, actor.name))


@router.get("/alert-rules/{rule_id}", tags=["报警规则管理"])
def get_rule(rule_id: UUID, _: Actor = Depends(require_actor), session: Session = Depends(get_session)):
    return rule_view(rules.get_rule(session, rule_id))


@router.put("/alert-rules/{rule_id}", tags=["报警规则管理"])
def update_rule(
    rule_id: UUID,
    body: RuleUpdate,
    actor: Actor = Depends(supervisor),
    session: Session = Depends(get_session),
):
    row = rules.update_rule(session, rule_id, body.expected_version, body.rule, actor.name, "")
    return rule_view(row)


@router.post("/alert-rules/{rule_id}/disable", tags=["报警规则管理"])
def disable_rule(
    rule_id: UUID,
    body: VersionedCommand,
    actor: Actor = Depends(supervisor),
    session: Session = Depends(get_session),
):
    return rule_view(rules.set_enabled(session, rule_id, body, actor.name, False))


@router.post("/alert-rules/{rule_id}/enable", tags=["报警规则管理"])
def enable_rule(
    rule_id: UUID,
    body: VersionedCommand,
    actor: Actor = Depends(supervisor),
    session: Session = Depends(get_session),
):
    return rule_view(rules.set_enabled(session, rule_id, body, actor.name, True))


@router.delete("/alert-rules/{rule_id}", tags=["报警规则管理"])
def delete_rule(
    rule_id: UUID,
    expected_version: int = Query(..., ge=1),
    actor: Actor = Depends(supervisor),
    session: Session = Depends(get_session),
):
    return rule_view(rules.archive_rule(session, rule_id, expected_version, actor.name))


@router.get("/alerts", tags=["报警记录管理"])
def list_alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _: Actor = Depends(require_actor),
    session: Session = Depends(get_session),
):
    return rules.list_events(session, page, page_size)


@router.get("/alerts/{event_id}", tags=["报警记录管理"])
def get_alert(event_id: UUID, _: Actor = Depends(require_actor), session: Session = Depends(get_session)):
    return handling.detail(session, event_id)


@router.post("/alerts/{event_id}/acknowledge", tags=["报警记录管理"])
def acknowledge(
    event_id: UUID,
    body: VersionedCommand,
    actor: Actor = Depends(handler),
    session: Session = Depends(get_session),
):
    event = handling.acknowledge(session, event_id, body, actor.name)
    return {"id": str(event.id), "status": event.status, "version": event.version}


@router.post("/alerts/{event_id}/feedback", tags=["报警记录管理"])
def feedback(
    event_id: UUID,
    body: ProcessingFeedback,
    actor: Actor = Depends(handler),
    session: Session = Depends(get_session),
):
    event = handling.feedback(session, event_id, body, actor.name, actor.role)
    return {"id": str(event.id), "status": event.status, "version": event.version}


@router.post("/alerts/{event_id}/close", tags=["报警记录管理"])
def close(
    event_id: UUID,
    body: VersionedCommand,
    actor: Actor = Depends(handler),
    session: Session = Depends(get_session),
):
    event = handling.close(session, event_id, body, actor.name, datetime.now(UTC))
    return {"id": str(event.id), "status": event.status, "version": event.version, "closed_at": event.closed_at.isoformat()}


@router.post("/alerts/{event_id}/analyses", tags=["智能研判"])
def request_analysis(
    event_id: UUID,
    body: AnalysisRequest,
    _: Actor = Depends(handler),
    session: Session = Depends(get_session),
):
    run = analysis.request(session, event_id, body, datetime.now(UTC))
    return {"id": str(run.id), "status": run.status, "request_key": run.request_key}


@router.get("/analysis-runs/{run_id}", tags=["智能研判"])
def get_run(run_id: UUID, _: Actor = Depends(require_actor), session: Session = Depends(get_session)):
    return analysis.get_run(session, run_id)


@router.get("/analysis-reports", tags=["智能研判"])
def list_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _: Actor = Depends(require_actor),
    session: Session = Depends(get_session),
):
    return analysis.list_reports(session, page, page_size)


@router.get("/alerts/{event_id}/notifications", tags=["消息通知"])
def notification_history(event_id: UUID, _: Actor = Depends(require_actor), session: Session = Depends(get_session)):
    return {"items": notifications.list_for_event(session, event_id)}


@router.get("/knowledge", tags=["设备知识"])
def search_knowledge(
    model_key: str = Query(min_length=1),
    symptom: str = Query(default=""),
    _: Actor = Depends(require_actor),
    session: Session = Depends(get_session),
):
    return {"items": knowledge.search(session, model_key, symptom)}


@router.post("/knowledge", tags=["设备知识"])
def add_knowledge(body: KnowledgeDraft, actor: Actor = Depends(supervisor), session: Session = Depends(get_session)):
    row = knowledge.add(session, body, actor.name)
    return {"id": str(row.id), "model_key": row.model_key, "revision": row.revision, "status": row.status}


@router.post("/knowledge/{passage_id}/accept", tags=["设备知识"])
def accept_knowledge(
    passage_id: UUID, actor: Actor = Depends(supervisor), session: Session = Depends(get_session)
):
    row = knowledge.review(session, passage_id, actor.name, "accepted")
    return {"id": str(row.id), "status": row.status, "revision": row.revision}


@router.post("/knowledge/{passage_id}/withdraw", tags=["设备知识"])
def withdraw_knowledge(
    passage_id: UUID, actor: Actor = Depends(supervisor), session: Session = Depends(get_session)
):
    row = knowledge.review(session, passage_id, actor.name, "withdrawn")
    return {"id": str(row.id), "status": row.status, "revision": row.revision}
