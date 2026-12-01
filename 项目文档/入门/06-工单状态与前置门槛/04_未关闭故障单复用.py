"""案例06-04 未关闭故障单复用。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.orders import reuse_or_create, transition

def main():
    orders = []
    candidate = dict(order_number="WO-001", device_id="MOTOR-001", fault_type="润滑不足", status="待处理")
    first, created = reuse_or_create(candidate, orders)
    assert created and len(orders) == 1
    second, created = reuse_or_create({**candidate, "order_number": "WO-002"}, orders)
    assert not created and second is first and len(orders) == 1
    assert "沿用" in second["repeat_note"]
    print("第二次仍一张：", orders)
    transition(first, "进行中"); transition(first, "已完成")
    _, created = reuse_or_create({**candidate, "order_number": "WO-003"}, orders)
    assert created and len(orders) == 2
    print("旧单完成后，新的故障允许新建：", orders)
    # 这是单进程列表规则，不能据此承诺数据库并发幂等。

if __name__ == "__main__": main()
