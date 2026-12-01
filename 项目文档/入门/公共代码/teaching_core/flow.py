"""共享教学图；03各小例展示组图API，05复用本图，不再改业务规则。"""
from typing import TypedDict
from langgraph.graph import StateGraph, END
from .rules import monitor, diagnose, plan


class State(TypedDict, total=False):
    sensor_data: dict
    monitor_result: dict
    diagnosis_result: dict
    plan_result: dict
    report_result: dict
    trace: list[str]
    settled: bool
    error: str


def monitor_node(state):
    return dict(monitor_result=monitor(state["sensor_data"]), trace=state.get("trace", []) + ["巡检"])


def diagnose_node(state):
    return dict(diagnosis_result=diagnose(state["sensor_data"], state["monitor_result"]),
                trace=state["trace"] + ["诊断"])


def planner_node(state):
    return dict(plan_result=plan(state["diagnosis_result"]), trace=state["trace"] + ["规划"])


def report_node(state):
    return dict(report_result={"summary": f"{state['diagnosis_result']['primary_fault']}；{state['plan_result']['maintenance_action']}"},
                trace=state["trace"] + ["报告"])


def settle_node(state):
    return dict(settled=True, trace=state["trace"] + ["结算"])


def build_workflow(fail_at=None):
    """error是业务字段，不因invoke返回终态就认定成功。"""
    graph = StateGraph(State)
    names = {"monitor": monitor_node, "diagnose": diagnose_node, "planner": planner_node,
             "report": report_node, "settle": settle_node}
    for name, fn in names.items():
        def guarded(state, _name=name, _fn=fn):
            if state.get("error"):
                return {}
            try:
                if _name == fail_at:
                    raise RuntimeError(f"教学注入：{_name}失败")
                return _fn(state)
            except Exception as exc:
                return {"error": str(exc)}
        graph.add_node(name, guarded)
    graph.set_entry_point("monitor")
    def route(state):
        if state.get("error"):
            return "end"
        return "diagnose" if state["monitor_result"]["requires_diagnosis"] else "settle"
    graph.add_conditional_edges("monitor", route, {"end": END, "diagnose": "diagnose", "settle": "settle"})
    for left, right in [("diagnose", "planner"), ("planner", "report"), ("report", "settle")]:
        graph.add_edge(left, right)
    graph.add_edge("settle", END)
    return graph.compile()
