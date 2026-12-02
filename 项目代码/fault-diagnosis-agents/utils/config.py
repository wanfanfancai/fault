"""Configuration management using Pydantic settings."""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_reload: bool = True

    # Frontend Configuration
    web_port: int = 5173

    # Database Configuration
    database_url: str = "postgresql+asyncpg://fault:fault@localhost:5432/industrial_fault"

    # LangChain Configuration
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4"

    # Qwen LLM Configuration (DashScope, OpenAI-compatible)
    qwen_api_key: Optional[str] = None
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model: str = "qwen-plus"

    # Logging
    log_level: str = "INFO"

    # Sensor Simulation
    sensor_interval: int = 5
    anomaly_probability: float = 0.15

    # Alert Thresholds
    temp_warning: float = 80.0
    temp_critical: float = 100.0
    vibration_warning: float = 5.0
    vibration_critical: float = 8.0
    current_warning: float = 150.0
    current_critical: float = 200.0
    pressure_warning: float = 3.0
    pressure_critical: float = 2.0


settings = Settings()
