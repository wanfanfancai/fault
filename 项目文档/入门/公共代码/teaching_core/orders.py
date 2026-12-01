"""从工程摘取的状态规则教学子集；无数据库副作用。"""
TRANSITIONS = {"待处理": {"进行中", "已取消"}, "进行中": {"已完成", "已取消"}}


def transition(order, target):
    if target not in TRANSITIONS.get(order["status"], set()):
        raise ValueError(f"{order['status']}不能改成{target}")
    if target == "已完成" and order.get("check_stage") in ("待核查刀具", "待复测"):
        raise ValueError("请先完成前置核查")
    order["status"] = target
    return order


def confirm_tool(order, normal):
    if order["status"] != "进行中" or order.get("check_stage") != "待核查刀具":
        raise ValueError("只有进行中的刀具核查可以确认")
    if normal:
        order.update(status="待处理", check_stage="轴承", fault_type="轴承磨损", maintenance_action="更换零部件")
    else:
        order.update(status="已完成", check_stage="刀具异常")
    # 两个分支都不是“维修完工”，本函数不返回恢复标志。
    return order


def reuse_or_create(candidate, orders):
    for old in orders:
        if old["device_id"] == candidate["device_id"] and old.get("order_kind", "故障") == "故障" and old["status"] in ("待处理", "进行中"):
            old["repeat_note"] = f"本轮仍诊断为{candidate['fault_type']}，沿用未关闭工单"
            return old, False
    created = dict(candidate)
    created.setdefault("status", "待处理")
    orders.append(created)
    return created, True
