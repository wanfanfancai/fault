"""案例03-04 条件边与统一结算。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from langgraph.graph import StateGraph, END
from teaching_core.samples import sample
from teaching_core.flow import State, monitor_node, diagnose_node, planner_node, report_node, settle_node

def main():
    g = StateGraph(State)
    for name, fn in [("monitor", monitor_node), ("diagnose", diagnose_node), ("planner", planner_node),
                     ("report", report_node), ("settle", settle_node)]: g.add_node(name, fn)
    g.set_entry_point("monitor")
    def route(state): return "diagnose" if state["monitor_result"]["requires_diagnosis"] else "settle"
    g.add_conditional_edges("monitor", route, {"diagnose": "diagnose", "settle": "settle"})
    for a, b in [("diagnose", "planner"), ("planner", "report"), ("report", "settle")]: g.add_edge(a, b)
    g.add_edge("settle", END)
    app = g.compile()
    for name in ["NORMAL", "WARNING"]:
        result = app.invoke({"sensor_data": sample(name), "trace": []})
        print(name, result["trace"])
        assert result["settled"] is True
        if name == "NORMAL": assert result["trace"] == ["巡检", "结算"] and "diagnosis_result" not in result
    # 练习：把正常分支指向END，观察settled消失。

if __name__ == "__main__": main()
