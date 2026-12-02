"""分析运行采用短事务领取、事务外查询/推理、短事务落结果。"""

import hashlib
import json
import logging
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.core.clock import as_utc
from app.core.errors import (
    Conflict,
    HistoryUnavailable,
    NotFound,
    RetryableDependencyError,
)
from app.domain.contracts import AnalysisRequest
from app.infrastructure.knowledge import KnowledgeAdapter
from app.infrastructure.llm import ModelAdapter
from app.infrastructure.models import (
    AnalysisReportRow,
    AnalysisRunRow,
    AlertEventRow,
    OutboxEventRow,
)
from app.infrastructure.telemetry import InfluxHistoryAdapter, MAX_HISTORY_POINTS
from app.modules.analysis.workflow import BoundSteps, build_analysis_graph

TERMINAL = {"REPORT_READY", "PENDING_REVIEW", "FAILED"}
MAX_ANALYSIS_ATTEMPTS = 4  # 首次执行加 Celery 最多三次重试。
HISTORY_BEFORE = timedelta(minutes=30)
HISTORY_AFTER = timedelta(minutes=5)  # 开发默认窗口，现场接入时按诊断需求评审。
logger = logging.getLogger(__name__)


class AnalysisService:
    def __init__(self, history=None, model=None, knowledge=None):
        self.history = history or InfluxHistoryAdapter()
        self.model = model or ModelAdapter()
        self.knowledge = knowledge or KnowledgeAdapter()

    def run(self, session: Session, run_id: str, now: datetime | None = None) -> dict:
        """仅在专用 Worker 会话调用；内部拥有领取和结果提交事务。"""
        now = as_utc(now or datetime.now(UTC))
        identifier = UUID(str(run_id))
        run = session.get(AnalysisRunRow, identifier, populate_existing=True)
        if run is None:
            raise NotFound("分析运行不存在")
        if run.status in TERMINAL:
            status = run.status
            session.commit()  # 关闭读取事务，不能带着连接等待后续工作。
            return {"run_id": str(identifier), "status": status, "idempotent": True}
        token = uuid4()
        ledger = dict(run.result or {})
        attempt = int(ledger.get("execution_attempts", 0)) + 1
        ledger["execution_attempts"] = attempt
        claimed = session.execute(
            update(AnalysisRunRow)
            .where(
                AnalysisRunRow.id == identifier,
                AnalysisRunRow.status.in_(["QUEUED", "RETRY_WAIT", "RUNNING"]),
                AnalysisRunRow.lease_token == run.lease_token,
                or_(
                    AnalysisRunRow.lease_until.is_(None),
                    AnalysisRunRow.lease_until < now,
                ),
            )
            .execution_options(synchronize_session=False)
            .values(
                status="RUNNING",
                lease_token=token,
                lease_until=now + timedelta(minutes=5),
                result=ledger,
            )
        )
        if claimed.rowcount != 1:
            session.rollback()
            return self._current(session, identifier)
        # 同事务留一个到期兜底消息：Worker 在网络调用中退出，原任务即使未重投也能恢复。
        # 正常终态会取消仍待发的兜底消息；消息重复消费依旧受本运行的令牌保护。
        session.add(
            OutboxEventRow(
                event_key=f"analysis-rescue:{identifier}:{token}",
                kind="AGENT_ANALYSIS",
                reference_id=identifier,
                status="PENDING",
                available_at=now + timedelta(minutes=5, seconds=1),
                payload={"run_id": str(identifier)},
            )
        )
        session.commit()  # 领取可见后释放行锁，外部 IO 不在此事务中。
        if attempt > MAX_ANALYSIS_ATTEMPTS:
            if not self._finish(
                session,
                identifier,
                token,
                "FAILED",
                {"reason": "RETRY_EXHAUSTED", "terminal": True},
            ):
                return self._current(session, identifier)
            return {"run_id": str(identifier), "status": "FAILED", "idempotent": False}
        try:
            prepared = self._prepare_evidence(session, identifier)
            session.commit()  # 档案/知识读取完成，释放读取事务。
            evidence = self._evidence(prepared, now)
            final = build_analysis_graph(BoundSteps(evidence, self.model)).invoke(
                {"run_id": str(identifier), "event_id": prepared["event_id"]}
            )
            if final.get("report_payload"):
                report = AnalysisReportRow(
                    run_id=identifier,
                    event_id=UUID(prepared["event_id"]),
                    content={
                        "result": final["report_payload"],
                        "evidence_status": evidence["history_status"],
                        "evidence_coverage": evidence["history_coverage"],
                        "evidence_warnings": evidence.get("warnings", []),
                        "closes_alert": False,
                    },
                )
                if not self._finish(
                    session,
                    identifier,
                    token,
                    "REPORT_READY",
                    {"reason": "REPORT_READY"},
                    report,
                ):
                    return self._current(session, identifier)
                return {
                    "run_id": str(identifier),
                    "status": "REPORT_READY",
                    "idempotent": False,
                }
            status = "PENDING_REVIEW" if final.get("review_required") else "FAILED"
            result = {
                "reason": final.get("error_code", status),
                "message": final.get("error") or "分析没有形成报告",
                "terminal": True,
            }
        except (RetryableDependencyError, OperationalError) as error:
            session.rollback()
            status = "FAILED" if attempt >= MAX_ANALYSIS_ATTEMPTS else "RETRY_WAIT"
            finished = self._finish(
                session,
                identifier,
                token,
                status,
                {
                    "reason": "RETRY_EXHAUSTED"
                    if status == "FAILED"
                    else "DEPENDENCY_RETRY",
                    "message": str(error),
                    "terminal": status == "FAILED",
                },
            )
            if not finished:
                return self._current(session, identifier)
            if status == "RETRY_WAIT":
                if isinstance(error, RetryableDependencyError):
                    raise
                raise RetryableDependencyError("分析数据库操作暂时不可用") from error
            return {"run_id": str(identifier), "status": status, "idempotent": False}
        except HistoryUnavailable as error:
            # 历史为空或质量不够是终态待人工，不在这里延迟重查。网络故障才走上面的有限重试。
            session.rollback()
            status, result = (
                "PENDING_REVIEW",
                {
                    "reason": "HISTORY_UNAVAILABLE",
                    "message": str(error),
                    "terminal": True,
                },
            )
        except Exception as error:
            session.rollback()
            logger.exception("分析运行失败 run_id=%s", identifier)
            status, result = (
                "FAILED",
                {"reason": "ANALYSIS_FAILED", "message": str(error), "terminal": True},
            )
        if not self._finish(session, identifier, token, status, result):
            return self._current(session, identifier)
        return {"run_id": str(identifier), "status": status, "idempotent": False}

    def _prepare_evidence(self, session: Session, run_id: UUID) -> dict:
        run = session.get(AnalysisRunRow, run_id, populate_existing=True)
        event = session.get(AlertEventRow, run.event_id)
        if event is None:
            raise NotFound("分析关联的告警不存在")
        stored = deepcopy(event.evidence or {})
        product_key = (stored.get("rule") or {}).get("product_key") or ""
        rows = self.knowledge.search(session, product_key, [event.channel])
        passages = [
            {
                "reference": f"passage:{index}",
                "title": row.title,
                "source": row.source,
                "revision": row.revision,
                "body": row.body,
            }
            for index, row in enumerate(rows)
        ]
        trigger = dict(stored.get("trigger") or {})
        trigger["reference"] = "trigger"
        return {
            "event_id": str(event.id),
            "event_version": event.version,
            "device_id": event.device_id,
            "channel": event.channel,
            "source_time": as_utc(event.source_time),
            "trigger": trigger,
            "rule": stored.get("rule"),
            "passages": passages,
        }

    def _evidence(self, prepared: dict, now: datetime) -> dict:
        trigger_time = prepared["source_time"]
        start, end = (
            trigger_time - HISTORY_BEFORE,
            min(now, trigger_time + HISTORY_AFTER),
        )
        if end < start:
            raise HistoryUnavailable("告警时间与分析时刻不一致，不能拼接历史证据")
        history = self.history.query_window(prepared["device_id"], start, end)
        if not history:
            raise HistoryUnavailable("历史窗口中没有测点")
        if len(history) > MAX_HISTORY_POINTS:
            raise HistoryUnavailable("历史点数超过分析预算")
        if any(point.device_id != prepared["device_id"] for point in history):
            raise HistoryUnavailable("历史响应混入其他设备")
        history = [
            point
            for point in history
            if point.quality.upper() == "GOOD"
            and point.unit.upper() not in {"UNKNOWN", "RAW", ""}
            and start <= as_utc(point.source_time) <= end
        ]
        if not history:
            raise HistoryUnavailable("历史没有质量、单位与时间均可确认的有效点")
        times = [as_utc(point.source_time) for point in history]
        warnings = []
        if min(times) > start or max(times) < end:
            warnings.append("历史未覆盖整个请求窗口，不得声称连续趋势完整")
        if not prepared["passages"]:
            warnings.append("未检索到适用资料，不能声称手册已经确认原因")
        if not any(point.channel == prepared["channel"] for point in history):
            warnings.append("缺少报警通道的历史，仅有其他通道旁证")
        return {
            "event_id": prepared["event_id"],
            "event_version": prepared["event_version"],
            "trigger": prepared["trigger"],
            "rule": prepared["rule"],
            "history": [
                {"reference": f"history:{index}", **point.model_dump(mode="json")}
                for index, point in enumerate(history)
            ],
            "passages": prepared["passages"],
            "history_status": "PARTIAL" if warnings else "AVAILABLE",
            "history_coverage": {
                "requested_start": start.isoformat(),
                "requested_end": end.isoformat(),
                "observed_start": min(times).isoformat(),
                "observed_end": max(times).isoformat(),
                "point_count": len(history),
            },
            "warnings": warnings,
        }

    def _finish(
        self,
        session: Session,
        run_id: UUID,
        token: UUID,
        status: str,
        result: dict,
        report: AnalysisReportRow | None = None,
    ) -> bool:
        run = session.get(AnalysisRunRow, run_id, populate_existing=True)
        ledger = {**(run.result or {}), **result} if run else result
        changed = session.execute(
            update(AnalysisRunRow)
            .where(
                AnalysisRunRow.id == run_id,
                AnalysisRunRow.lease_token == token,
                AnalysisRunRow.status == "RUNNING",
            )
            .execution_options(synchronize_session=False)
            .values(status=status, result=ledger, lease_token=None, lease_until=None)
        )
        if changed.rowcount != 1:
            session.rollback()
            return False
        if status in TERMINAL:
            session.execute(
                update(OutboxEventRow)
                .where(
                    OutboxEventRow.reference_id == run_id,
                    OutboxEventRow.event_key.like(f"analysis-rescue:{run_id}:%"),
                    OutboxEventRow.status == "PENDING",
                )
                .execution_options(synchronize_session=False)
                .values(status="CANCELLED")
            )
        if report is not None:
            session.add(report)
        session.commit()  # 报告与终态一起提交；过期 Worker 不可单独插入报告。
        return True

    def _current(self, session: Session, run_id: UUID) -> dict:
        current = session.get(AnalysisRunRow, run_id, populate_existing=True)
        status = current.status if current else "MISSING"
        session.commit()
        return {"run_id": str(run_id), "status": status, "idempotent": True}

    def request(
        self, session: Session, event_id: UUID, body: AnalysisRequest, now: datetime
    ) -> AnalysisRunRow:
        event = session.get(AlertEventRow, event_id)
        if event is None:
            raise NotFound("告警不存在")
        payload = {
            "event_id": str(event_id),
            "expected_version": body.expected_version,
            "note": body.note,
        }
        fingerprint = hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()

        def existing_request():
            existing = session.scalar(
                select(AnalysisRunRow).where(
                    AnalysisRunRow.request_key == str(body.request_key)
                )
            )
            if existing is None:
                return None
            if existing.event_id != event_id:
                raise Conflict("复评请求号已被其他告警使用")
            previous = (existing.result or {}).get("request_fingerprint")
            if previous and previous != fingerprint:
                raise Conflict("相同复评请求号不能对应不同的请求内容")
            return existing

        existing = existing_request()
        if existing is not None:
            return existing  # 同一请求重放，不因告警后来更新版本而重复创建。
        if event.version != body.expected_version:
            raise Conflict(f"告警版本已变化，当前版本是 {event.version}")
        run = AnalysisRunRow(
            request_key=str(body.request_key),
            event_id=event_id,
            status="QUEUED",
            result={"request": payload, "request_fingerprint": fingerprint},
        )
        try:
            with session.begin_nested():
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
                session.flush()
        except IntegrityError:
            winner = existing_request()
            if winner is None:
                raise
            return winner
        return run

    def get_run(self, session: Session, run_id: UUID) -> dict:
        run = session.get(AnalysisRunRow, run_id)
        if run is None:
            raise NotFound("分析运行不存在")
        report = session.scalar(
            select(AnalysisReportRow).where(AnalysisReportRow.run_id == run.id)
        )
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
