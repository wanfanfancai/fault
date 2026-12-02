from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import Conflict, HistoryUnavailable, NotFound
from app.domain.contracts import AnalysisRequest
from app.infrastructure.knowledge import KnowledgeAdapter
from app.infrastructure.llm import ModelAdapter
from app.infrastructure.models import AnalysisReportRow, AnalysisRunRow, AlertEventRow, OutboxEventRow
from app.infrastructure.telemetry import InfluxHistoryAdapter
from app.modules.analysis.workflow import BoundSteps, build_analysis_graph

TERMINAL = {"REPORT_READY", "PENDING_REVIEW", "FAILED"}


class AnalysisService:
    def __init__(self, history=None, model=None, knowledge=None):
        self.history = history or InfluxHistoryAdapter()
        self.model = model or ModelAdapter()
        self.knowledge = knowledge or KnowledgeAdapter()

    def run(self, session: Session, run_id: str, now: datetime | None = None) -> dict:
        now = now or datetime.now(UTC)
        run = session.get(AnalysisRunRow, UUID(str(run_id)))
        if run is None:
            raise NotFound("分析运行不存在")
        if run.status in TERMINAL:
            return {"run_id": str(run.id), "status": run.status, "idempotent": True}
        token = uuid4()
        claimed = session.execute(
            update(AnalysisRunRow)
            .where(
                AnalysisRunRow.id == run.id,
                AnalysisRunRow.status.in_(["QUEUED", "RUNNING"]),
                or_(AnalysisRunRow.lease_until.is_(None), AnalysisRunRow.lease_until < now),
            )
            .values(status="RUNNING", lease_token=token, lease_until=now + timedelta(minutes=5))
        )
        if claimed.rowcount != 1:
            session.refresh(run)
            return {"run_id": str(run.id), "status": run.status, "idempotent": True}
        session.flush()
        event = session.get(AlertEventRow, run.event_id)
        evidence, failure = self._evidence(session, event, now)
        if failure:
            self._finish(session, run, token, "PENDING_REVIEW", failure)
            return {"run_id": str(run.id), "status": "PENDING_REVIEW", "idempotent": False}
        final = build_analysis_graph(BoundSteps(evidence, self.model)).invoke(
            {"run_id": str(run.id), "event_id": str(event.id)}
        )
        if final.get("report_payload"):
            session.add(
                AnalysisReportRow(
                    run_id=run.id,
                    event_id=event.id,
                    content={
                        "result": final["report_payload"],
                        "evidence_status": evidence.get("history_status"),
                        "closes_alert": False,
                    },
                )
            )
            self._finish(session, run, token, "REPORT_READY", {"reason": "REPORT_READY"})
            return {"run_id": str(run.id), "status": "REPORT_READY", "idempotent": False}
        message = final.get("error") or "分析没有形成报告"
        status = "PENDING_REVIEW" if "未配置" in message or "校验" in message else "FAILED"
        self._finish(session, run, token, status, {"reason": status, "message": message, "terminal": True})
        return {"run_id": str(run.id), "status": status, "idempotent": False}

    def request(self, session: Session, event_id: UUID, body: AnalysisRequest, now: datetime) -> AnalysisRunRow:
        event = session.get(AlertEventRow, event_id)
        if event is None:
            raise NotFound("告警不存在")
        if event.version != body.expected_version:
            raise Conflict(f"告警版本已变化，当前版本是 {event.version}")
        existing = session.scalar(
            select(AnalysisRunRow).where(AnalysisRunRow.request_key == str(body.request_key))
        )
        if existing is not None:
            return existing
        run = AnalysisRunRow(request_key=str(body.request_key), event_id=event.id, status="QUEUED", result={})
        session.add(run)
        session.flush()
        session.add(
            OutboxEventRow(
                event_key=f"analysis:{run.id}",
                kind="AGENT_ANALYSIS",
                reference_id=run.id,
                status="PENDING",
                available_at=now,
                payload={"run_id": str(run.id)},
            )
        )
        return run

    def get_run(self, session: Session, run_id: UUID) -> dict:
        run = session.get(AnalysisRunRow, run_id)
        if run is None:
            raise NotFound("分析运行不存在")
        report = session.scalar(select(AnalysisReportRow).where(AnalysisReportRow.run_id == run.id))
        return {
            "id": str(run.id),
            "event_id": str(run.event_id),
            "status": run.status,
            "request_key": run.request_key,
            "result": run.result,
            "report_id": str(report.id) if report else None,
        }

    def list_reports(self, session: Session, page: int, page_size: int) -> dict:
        total = session.scalar(select(func.count()).select_from(AnalysisReportRow)) or 0
        rows = session.scalars(
            select(AnalysisReportRow)
            .order_by(AnalysisReportRow.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "items": [
                {
                    "id": str(row.id),
                    "run_id": str(row.run_id),
                    "event_id": str(row.event_id),
                    "content": row.content,
                }
                for row in rows
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    def _evidence(self, session: Session, event: AlertEventRow, now: datetime):
        start = event.source_time - timedelta(minutes=30)
        try:
            history = self.history.query_window(event.device_id, start, now)
        except HistoryUnavailable as error:
            return None, {"reason": "HISTORY_UNAVAILABLE", "message": str(error), "terminal": True}
        if not history:
            return None, {"reason": "HISTORY_EMPTY", "message": "历史窗口里没有点", "terminal": True}
        product_key = ((event.evidence or {}).get("rule") or {}).get("product_key") or ""
        passages = self.knowledge.search(session, product_key, [event.channel])
        trigger = dict((event.evidence or {}).get("trigger") or {})
        trigger["reference"] = "trigger"
        evidence = {
            "event_id": str(event.id),
            "trigger": trigger,
            "history": [
                {"reference": f"history:{index}", **point.model_dump(mode="json")}
                for index, point in enumerate(history)
            ],
            "passages": [
                {
                    "reference": f"passage:{index}",
                    "title": row.title,
                    "source": row.source,
                    "revision": row.revision,
                    "body": row.body,
                }
                for index, row in enumerate(passages)
            ],
            "history_status": "READY",
        }
        return evidence, None

    def _finish(self, session: Session, run: AnalysisRunRow, token, status: str, result: dict):
        session.execute(
            update(AnalysisRunRow)
            .where(AnalysisRunRow.id == run.id, AnalysisRunRow.lease_token == token)
            .values(status=status, result=result, lease_token=None, lease_until=None)
        )
