from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.domain.contracts import KnowledgeDraft
from app.infrastructure.knowledge import KnowledgeAdapter
from app.infrastructure.models import KnowledgePassageRow


class KnowledgeService:
    def add(self, session: Session, draft: KnowledgeDraft, actor: str) -> KnowledgePassageRow:
        row = KnowledgePassageRow(
            model_key=draft.model_key,
            title=draft.title,
            body=draft.body,
            source=draft.source,
            revision=draft.revision,
            actor=actor,
            status="pending_review",
        )
        session.add(row)
        session.flush()
        return row

    def review(self, session: Session, passage_id: UUID, actor: str, status: str) -> KnowledgePassageRow:
        if status not in {"accepted", "withdrawn"}:
            raise Conflict("资料只能审核通过或撤回")
        row = session.get(KnowledgePassageRow, passage_id)
        if row is None:
            raise NotFound("资料不存在")
        row.status = status
        row.actor = actor
        return row

    def search(self, session: Session, model_key: str, symptom: str) -> list[dict]:
        rows = KnowledgeAdapter().search(session, model_key, [symptom] if symptom else [])
        return [
            {
                "id": str(row.id),
                "model_key": row.model_key,
                "title": row.title,
                "source": row.source,
                "revision": row.revision,
                "status": row.status,
                "body": row.body,
            }
            for row in rows
        ]
