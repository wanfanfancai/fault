"""独立配置，不读取旧项目 utils.config。"""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MES_", env_file=".env", extra="ignore"
    )
    environment: str = "development"
    database_url: SecretStr = SecretStr(
        "postgresql+asyncpg://insight:insight_dev@127.0.0.1:15432/equipment_insight"
    )
    broker_url: SecretStr = SecretStr("amqp://insight:insight_dev@127.0.0.1:5673//")
    llm_provider: str = "qwen"
    llm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_model: str = "qwen-plus"
    llm_api_key: SecretStr = SecretStr("")
    ingest_token: SecretStr = SecretStr("")
    actors: str = ""
    influx_url: str = ""
    influx_token: SecretStr = SecretStr("")
    influx_org: str = ""
    influx_bucket: str = ""
    influx_measurement: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
