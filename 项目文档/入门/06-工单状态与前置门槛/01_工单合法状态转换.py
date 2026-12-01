"""案例06-01 工单合法状态转换。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.orders import transition, TRANSITIONS

def main():
    order = {"number": "WO-001", "status": "待处理"}
    print("状态表", TRANSITIONS)
    transition(order, "进行中"); print(order)
    transition(order, "已完成"); print(order)
    assert order["status"] == "已完成"
    try: transition(order, "进行中")
    except ValueError as exc: print("终态拒绝重新开始：", exc)
    else: raise AssertionError("终态不能随意回退")
    cancelled = {"status": "待处理"}; transition(cancelled, "已取消")
    assert cancelled["status"] == "已取消"

if __name__ == "__main__": main()
