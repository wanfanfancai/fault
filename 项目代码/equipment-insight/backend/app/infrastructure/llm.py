import json
from pathlib import Path

import httpx

from app.core.config import get_settings
from app.core.errors import ModelNotConfigured, RetryableDependencyError
from app.domain.contracts import AnalysisResult

PROMPT_DIR = Path(__file__).resolve().parents[1] / "modules" / "analysis" / "prompts"


class ModelAdapter:
    def analyze(self, evidence: dict, passages: list[dict]) -> AnalysisResult:
        settings = get_settings()
        key = settings.llm_api_key.get_secret_value().strip()
        if not key:
            raise ModelNotConfigured("未配置 MES_LLM_API_KEY，不能生成研判报告")
        diagnose = (PROMPT_DIR / "diagnose.v1.md").read_text(encoding="utf-8")
        report = (PROMPT_DIR / "report.v1.md").read_text(encoding="utf-8")
        payload = {
            "model": settings.llm_model,
            "temperature": 0,
            "max_tokens": 2048,
            "messages": [
                {"role": "system", "content": diagnose + "\n" + report},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "evidence": {**evidence, "passages": passages},
                            "output_schema": AnalysisResult.model_json_schema(),
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        }
        if len(payload["messages"][1]["content"].encode("utf-8")) > 512_000:
            raise ValueError("模型输入超过预算，请缩小历史或知识片段")
        try:
            response = httpx.post(
                settings.llm_base_url.rstrip("/") + "/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json=payload,
                timeout=30,
            )
        except httpx.TransportError as error:
            raise RetryableDependencyError("模型网络请求失败，可按策略重试") from error
        if response.status_code == 429 or response.status_code >= 500:
            raise RetryableDependencyError(
                f"模型暂时不可用：HTTP {response.status_code}"
            )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return AnalysisResult.model_validate(json.loads(content))
