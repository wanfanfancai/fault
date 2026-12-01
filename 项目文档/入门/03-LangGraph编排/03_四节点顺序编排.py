"""案例03-03 四节点顺序编排。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from langgraph.graph import StateGraph, END
from teaching_core.samples import sample
from teaching_core.flow import State, monitor_node, diagnose_node, planner_node, report_node

def main():
    g = StateGraph(State)
    for name, fn in [("monitor", monitor_node), ("diagnose", diagnose_node),
                     ("planner", planner_node), ("report", report_node)]: g.add_node(name, fn)
    g.set_entry_point("monitor")
    for a, b in [("monitor", "diagnose"), ("diagnose", "planner"), ("planner", "report")]: g.add_edge(a, b)
    g.add_edge("report", END)
    result = g.compile().invoke({"sensor_data": sample("WARNING"), "trace": []})
    print(result["trace"], result["report_result"])
    assert result["trace"] == ["巡检", "诊断", "规划", "报告"]
    assert result["diagnosis_result"]["primary_fault"] == "润滑不足"

if __name__ == "__main__": main()
