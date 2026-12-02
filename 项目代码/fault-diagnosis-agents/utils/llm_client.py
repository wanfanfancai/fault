"""Shared LLM client for Qwen (DashScope OpenAI-compatible)."""

from typing import Optional
from langchain_openai import ChatOpenAI
from utils.config import settings
from utils.logger import logger

# System prompts for each agent role
SYSTEM_PROMPTS = {
    "diagnose": "你是一位专业的工业设备故障诊断专家。请根据传感器数据和故障概率分布，生成详细的故障诊断分析报告。要求专业、准确、条理清晰。",
    "planner": "你是一位资深的设备维护工程师。请根据故障诊断结果，制定详细、可操作的维修策略和步骤。要求考虑安全性、效率和成本。",
    "report_risk": "你是一位设备管理专家。请根据设备诊断结果，生成专业的风险评估报告。要求结构完整、分析深入、建议可行。",
    "report_daily": "你是一位生产管理专家。请根据设备监控数据，生成专业的设备监控日报。要求数据准确、分析到位、建议合理。",
    "monitor": "你是一位设备监控专家。请根据传感器异常数据，生成专业的异常描述和初步分析。要求简洁、准确、有指导性。",
}


class LLMClient:
    """Singleton LLM client wrapping ChatOpenAI (DeepSeek-compatible)."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        if not settings.deepseek_api_key:
            logger.info("DEEPSEEK_API_KEY not configured, LLMClient disabled")
            self._llm = None
            return

        try:
            self._llm = ChatOpenAI(
                model=settings.deepseek_model,
                api_key=settings.deepseek_api_key,
                base_url=settings.deepseek_base_url,
                temperature=0.7,
                timeout=30,
                max_retries=2,
            )
            logger.info(
                f"LLMClient initialized with model={settings.deepseek_model} "
                f"base_url={settings.deepseek_base_url}"
            )
        except Exception as e:
            logger.error(f"Failed to initialize LLMClient: {e}")
            self._llm = None

    def is_available(self) -> bool:
        """Check if LLM client is available."""
        return self._llm is not None

    def invoke(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """
        Invoke LLM with system and user prompts.

        Args:
            system_prompt: System prompt for role setting
            user_prompt: User prompt with specific context

        Returns:
            Generated text or None if LLM unavailable/failed
        """
        if not self._llm:
            return None

        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            response = self._llm.invoke(messages)
            content = response.content.strip() if response.content else None
            if content:
                return content
            logger.warning("LLM returned empty content")
            return None
        except Exception as e:
            logger.error(f"LLM invocation failed: {e}")
            return None


def get_llm_client() -> LLMClient:
    """Get the shared LLM client instance."""
    return LLMClient()
