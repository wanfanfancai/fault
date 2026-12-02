import secrets
from dataclasses import dataclass
from urllib.parse import unquote

from fastapi import Depends, Header
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.core.errors import Forbidden, StorageUnavailable, Unauthorized
from app.infrastructure.database import get_session_factory


class ActorsUnconfigured(Unauthorized):
    code = "ACTORS_UNCONFIGURED"


class IngestTokenUnconfigured(Unauthorized):
    code = "INGEST_TOKEN_UNCONFIGURED"


@dataclass(frozen=True)
class Actor:
    name: str
    role: str


def parse_actors(raw: str) -> dict[str, str]:
    actors = {}
    for part in raw.split(","):
        name, separator, role = part.strip().partition(":")
        if separator and name.strip() and role.strip():
            actors[name.strip()] = role.strip()
    return actors


def require_actor(x_actor: str | None = Header(default=None)) -> Actor:
    actors = parse_actors(get_settings().actors)
    if not actors:
        raise ActorsUnconfigured("未配置 MES_ACTORS，不能处理业务")
    name = unquote((x_actor or "").strip())
    role = actors.get(name)
    if role is None:
        raise Unauthorized("请求头 X-Actor 不在已配置的人员里")
    return Actor(name=name, role=role)


def require_roles(*allowed: str):
    """按 MES_ACTORS 里的角色限制写操作。查询仍只要是已配置人员。"""

    def dependency(actor: Actor = Depends(require_actor)) -> Actor:
        if actor.role not in allowed:
            raise Forbidden("当前身份不能执行这个操作")
        return actor

    return dependency


def require_ingest(x_ingest_token: str | None = Header(default=None)):
    expected = get_settings().ingest_token.get_secret_value()
    if not expected:
        raise IngestTokenUnconfigured("未配置 MES_INGEST_TOKEN，拒绝接收测点")
    supplied = x_ingest_token or ""
    if not secrets.compare_digest(supplied, expected):
        raise Unauthorized("接入凭证不正确")
    return True


def get_session():
    try:
        session = get_session_factory()()
    except Exception as error:
        raise StorageUnavailable("数据库不可用") from error
    try:
        yield session
        if session.in_transaction():
            session.commit()
    except OperationalError as error:
        if session.in_transaction():
            session.rollback()
        raise StorageUnavailable("数据库不可用") from error
    except Exception:
        if session.in_transaction():
            session.rollback()
        raise
    finally:
        session.close()
