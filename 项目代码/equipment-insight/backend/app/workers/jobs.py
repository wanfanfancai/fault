from sqlalchemy.exc import OperationalError

from app.core.errors import RetryableDependencyError
from app.domain.contracts import AnalysisTaskRef, NotificationTaskRef
from app.infrastructure.database import get_session_factory
from app.infrastructure.messaging.contracts import ANALYSIS_TASK, NOTIFICATION_TASK
from app.modules.analysis.service import AnalysisService
from app.modules.notifications.service import NotificationService
from app.workers.celery_app import celery_app

OPTIONS = {
    "autoretry_for": (RetryableDependencyError,),
    "retry_backoff": True,
    "retry_jitter": True,
    "retry_kwargs": {"max_retries": 3},
}


def _run(work):
    session = get_session_factory()()
    try:
        result = work(session)
        session.commit()
        return result
    except OperationalError as error:
        session.rollback()
        raise RetryableDependencyError("数据库暂时不可用") from error
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@celery_app.task(name=NOTIFICATION_TASK, **OPTIONS)
def deliver_notification(delivery_id: str):
    ref = NotificationTaskRef(delivery_id=delivery_id)
    return _run(lambda session: NotificationService().deliver(session, str(ref.delivery_id)))


@celery_app.task(name=ANALYSIS_TASK, **OPTIONS)
def analyze_event(run_id: str):
    ref = AnalysisTaskRef(run_id=run_id)
    return _run(lambda session: AnalysisService().run(session, str(ref.run_id)))
