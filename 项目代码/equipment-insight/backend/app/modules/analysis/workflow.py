from typing import Any, Protocol, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.errors import ModelNotConfigured, RetryableDependencyError
from app.domain.contracts import AnalysisResult


class AnalysisState(TypedDict, total=False):
    run_id: str
    event_id: str
    evidence: dict[str, Any]
    hypotheses: list[dict[str, Any]]
    draft: dict[str, Any]
    validated_result: dict[str, Any]
    report_payload: dict[str, Any]
    error: str
    error_code: str
    review_required: bool


class AnalysisSteps(Protocol):
    def collect(self, state: AnalysisState) -> dict: ...
    def diagnose(self, state: AnalysisState) -> dict: ...
    def validate(self, state: AnalysisState) -> dict: ...
    def report(self, state: AnalysisState) -> dict: ...


class UnboundSteps:
    def collect(self, state):
        return {"error": "未绑定分析运行，不能生成报告"}

    def diagnose(self, state):
        return {}

    def validate(self, state):
        return {}

    def report(self, state):
        return {}


class BoundSteps:
    def __init__(self, evidence: dict, model):
        self.evidence = evidence
        self.model = model

    def collect(self, state):
        return {
            "evidence": self.evidence,
            "event_id": self.evidence.get("event_id", state.get("event_id")),
        }

    def diagnose(self, state):
        try:
            result = self.model.analyze(
                state["evidence"], state["evidence"].get("passages") or []
            )
        except RetryableDependencyError:
            raise
        except ModelNotConfigured as error:
            return {
                "error": str(error),
                "error_code": "MODEL_NOT_CONFIGURED",
                "review_required": True,
            }
        except (ValueError, KeyError, IndexError, TypeError) as error:
            return {
                "error": f"模型结果无法校验：{error}",
                "error_code": "MODEL_RESULT_INVALID",
                "review_required": True,
            }
        except Exception as error:
            return {"error": f"模型调用失败：{error}", "error_code": "MODEL_FAILED"}
        dumped = result.model_dump(mode="json")
        return {"hypotheses": dumped["hypotheses"], "draft": dumped}

    def validate(self, state):
        result = AnalysisResult.model_validate(state["draft"])
        errors = validate_analysis(result, state["evidence"])
        if errors:
            return {
                "error": "结果校验未通过：" + "；".join(errors),
                "error_code": "RESULT_INVALID",
                "review_required": True,
            }
        return {"validated_result": result.model_dump(mode="json")}

    def report(self, state):
        if not state.get("validated_result"):
            return {
                "error": "没有通过校验的结果，不能写报告",
                "error_code": "RESULT_MISSING",
                "review_required": True,
            }
        return {"report_payload": state["validated_result"]}


def validate_analysis(result: AnalysisResult, evidence: dict) -> list[str]:
    known = set()
    trigger = evidence.get("trigger") or {}
    if trigger.get("reference"):
        known.add(trigger["reference"])
    for item in evidence.get("history") or []:
        if item.get("reference"):
            known.add(item["reference"])
    for item in evidence.get("passages") or []:
        if item.get("reference"):
            known.add(item["reference"])
    errors = []
    if str(result.event_id) != str(evidence.get("event_id")):
        errors.append("分析结果的事件编号与本次事件不一致")
    if not result.hypotheses and not result.uncertainties:
        errors.append("缺少假设或不确定性说明")
    for hypothesis in result.hypotheses:
        refs = hypothesis.supporting + hypothesis.opposing
        if not refs and not hypothesis.missing_checks:
            errors.append("假设没有证据引用，也没有缺失项")
        for ref in refs:
            if ref.reference not in known:
                errors.append(f"引用不在本次证据内：{ref.reference}")
    for suggestion in result.suggestions:
        if "关闭告警" in suggestion or "下发" in suggestion:
            errors.append("建议越权")
    return errors


def _halt(state):
    return {}


def _next(name: str):
    def route(state):
        if state.get("error"):
            return "halt"
        if name == "report" and not state.get("validated_result"):
            return "halt"
        return name

    return route


def build_analysis_graph(steps: AnalysisSteps | None = None):
    steps = steps or UnboundSteps()
    graph = StateGraph(AnalysisState)
    graph.add_node("collect", steps.collect)
    graph.add_node("diagnose", steps.diagnose)
    graph.add_node("validate", steps.validate)
    graph.add_node("report", steps.report)
    graph.add_node("halt", _halt)
    graph.add_edge(START, "collect")
    graph.add_conditional_edges("collect", _next("diagnose"), ["diagnose", "halt"])
    graph.add_conditional_edges("diagnose", _next("validate"), ["validate", "halt"])
    graph.add_conditional_edges("validate", _next("report"), ["report", "halt"])
    graph.add_edge("report", END)
    graph.add_edge("halt", END)
    return graph.compile()
