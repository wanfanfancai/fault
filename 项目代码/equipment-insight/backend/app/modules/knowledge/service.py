from sqlalchemy.orm import Session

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
        )
        session.add(row)
        session.flush()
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
                "body": row.body,
            }
            for row in rows
        ]
