from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.models import KnowledgePassageRow


class KnowledgeAdapter:
    def search(self, session: Session, model_key: str, symptoms: list[str]) -> list[KnowledgePassageRow]:
        if not model_key:
            return []
        rows = session.scalars(
            select(KnowledgePassageRow).where(
                KnowledgePassageRow.model_key == model_key,
                KnowledgePassageRow.status == "accepted",
            )
        ).all()
        if not symptoms:
            return []
        matched = []
        for row in rows:
            text = f"{row.title}\n{row.body}"
            if any(symptom and symptom in text for symptom in symptoms):
                matched.append(row)
        return matched
