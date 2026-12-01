"""案例06-03 刀具核查前置门槛。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from copy import deepcopy
from teaching_core.orders import transition, confirm_tool

def main():
    original = dict(number="WO-001", device_id="CNC-001", status="进行中", check_stage="待核查刀具")
    stock = {"轴承": 1}
    try: transition(deepcopy(original), "已完成")
    except ValueError as exc: print("前置门槛拒绝直接完工：", exc)
    else: raise AssertionError("待核查不能直接完工")
    good = confirm_tool(deepcopy(original), normal=True)
    bad = confirm_tool(deepcopy(original), normal=False)
    assert good["status"] == "待处理" and good["maintenance_action"] == "更换零部件"
    assert bad["status"] == "已完成" and bad["check_stage"] == "刀具异常"
    assert stock["轴承"] == 1  # 只是核查，没有在确认前锁库存。
    assert "recovery" not in bad
    print("刀具正常→", good, "刀具异常→", bad, "库存仍为", stock, sep="\n")
    # 后续备件预留不在本例；复测门槛可按相同模式迁移。

if __name__ == "__main__": main()
