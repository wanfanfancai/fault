from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.domain.contracts import AlertRuleDraft, VersionedCommand
from app.infrastructure.models import AlertEventRow, AlertRuleRow, RuleAuditRow


class AlertingService:
    def create_rule(self, session: Session, draft: AlertRuleDraft, actor: str) -> AlertRuleRow:
        row = AlertRuleRow(
            name=draft.name,
            plant_id=draft.plant_id,
            product_key=draft.product_key,
            device_id=draft.device_id,
            channel=draft.channel,
            version=1,
            enabled=draft.enabled,
            archived=False,
            definition=draft.model_dump(mode="json"),
        )
        session.add(row)
        session.flush()
        self._audit(session, row, "create", actor, "")
        return row

    def update_rule(self, session: Session, rule_id: UUID, expected_version: int, draft: AlertRuleDraft, actor: str, note: str):
        row = self._locked(session, rule_id, expected_version)
        if row.archived:
            raise Conflict("已归档的规则不能修改")
        row.name = draft.name
        row.plant_id = draft.plant_id
        row.product_key = draft.product_key
        row.device_id = draft.device_id
        row.channel = draft.channel
        row.enabled = draft.enabled
        row.version += 1
        row.definition = draft.model_dump(mode="json")
        self._audit(session, row, "update", actor, note)
        return row

    def set_enabled(self, session: Session, rule_id: UUID, command: VersionedCommand, actor: str, enabled: bool):
        row = self._locked(session, rule_id, command.expected_version)
        if row.archived:
            raise Conflict("已归档的规则不能启停")
        row.enabled = enabled
        row.version += 1
        definition = dict(row.definition)
        definition["enabled"] = enabled
        row.definition = definition
        self._audit(session, row, "enable" if enabled else "disable", actor, command.note)
        return row

    def archive_rule(self, session: Session, rule_id: UUID, expected_version: int, actor: str):
        row = self._locked(session, rule_id, expected_version)
        if row.archived:
            raise Conflict("规则已经归档")
        row.archived = True
        row.enabled = False
        row.version += 1
        self._audit(session, row, "archive", actor, "保留历史事件引用，不物理删除")
        return row

    def get_rule(self, session: Session, rule_id: UUID) -> AlertRuleRow:
        row = session.get(AlertRuleRow, rule_id)
        if row is None:
            raise NotFound("规则不存在")
        return row

    def list_rules(self, session: Session, page: int, page_size: int) -> dict:
        total = session.scalar(select(func.count()).select_from(AlertRuleRow)) or 0
        rows = session.scalars(
            select(AlertRuleRow).order_by(AlertRuleRow.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
        return {"items": [rule_view(row) for row in rows], "total": total, "page": page, "page_size": page_size}

    def list_events(self, session: Session, page: int, page_size: int) -> dict:
        total = session.scalar(select(func.count()).select_from(AlertEventRow)) or 0
        rows = session.scalars(
            select(AlertEventRow).order_by(AlertEventRow.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
        return {"items": [event_summary(row) for row in rows], "total": total, "page": page, "page_size": page_size}

    def _locked(self, session: Session, rule_id: UUID, expected_version: int) -> AlertRuleRow:
        row = self.get_rule(session, rule_id)
        if row.version != expected_version:
            raise Conflict(f"规则版本已变化，当前版本是 {row.version}")
        return row

    def _audit(self, session: Session, row: AlertRuleRow, action: str, actor: str, note: str):
        session.add(
            RuleAuditRow(
                rule_id=row.id,
                version=row.version,
                action=action,
                actor=actor,
                note=note,
                definition=row.definition,
            )
        )


def rule_view(row: AlertRuleRow) -> dict:
    return {
        "id": str(row.id),
        "version": row.version,
        "enabled": row.enabled,
        "archived": row.archived,
        "definition": row.definition,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def event_summary(row: AlertEventRow) -> dict:
    return {
        "id": str(row.id),
        "event_key": row.event_key,
        "plant_id": row.plant_id,
        "device_id": row.device_id,
        "channel": row.channel,
        "status": row.status,
        "version": row.version,
        "source_time": row.source_time.isoformat(),
        "recovered_at": row.recovered_at.isoformat() if row.recovered_at else None,
        "closed_at": row.closed_at.isoformat() if row.closed_at else None,
        "assignee": row.assignee,
    }
