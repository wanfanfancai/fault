"""案例03-02 共享State与增量返回。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from typing import TypedDict
from langgraph.graph import StateGraph, END
from teaching_core.samples import sample
from teaching_core.rules import monitor, diagnose

class State(TypedDict, total=False):
    sensor_data: dict
    monitor_result: dict
    diagnosis_result: dict
    # 练习：加入temporary: str，再看未声明字段是否能返回。

def inspect_node(state):
    return {"monitor_result": monitor(state["sensor_data"]), "temporary": "未声明字段"}

def diagnose_node(state):
    return {"diagnosis_result": diagnose(state["sensor_data"], state["monitor_result"])}

def main():
    g = StateGraph(State)
    g.add_node("inspect", inspect_node); g.add_node("diagnose", diagnose_node)
    g.set_entry_point("inspect"); g.add_edge("inspect", "diagnose"); g.add_edge("diagnose", END)
    result = g.compile().invoke({"sensor_data": sample("WARNING")})
    print("终态字段", list(result), "主故障", result["diagnosis_result"]["primary_fault"])
    assert all(k in result for k in ["sensor_data", "monitor_result", "diagnosis_result"])
    assert "temporary" not in result

if __name__ == "__main__": main()
