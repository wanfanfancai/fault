"""06-02 前置条件与业务校验｜项目例子。
输入：进行中、待核查刀具的工单；正常/异常两种核查结果
预期：直接完工被拒绝；正常转轴承维修，异常只完成核查
先看README，预测后运行；main中的断言用于自行检查。
"""
from copy import deepcopy

def finish(order):
    if order['status'] != '进行中':
        raise ValueError('只有进行中可以完成')
    if order.get('check_stage') in ('待核查刀具', '待复测'):
        raise ValueError('先完成前置核查')
    order['status'] = '已完成'

def confirm_tool(order, normal):
    if order['status'] != '进行中' or order['check_stage'] != '待核查刀具':
        raise ValueError('核查状态不符')
    if normal:
        order.update(status='待处理', check_stage='轴承', fault_type='轴承磨损', maintenance_action='更换零部件')
    else:
        order.update(status='已完成', check_stage='刀具异常')

def main():
    original = {'status': '进行中', 'check_stage': '待核查刀具'}
    blocked = deepcopy(original)
    try:
        finish(blocked)
    except ValueError as exc:
        print(exc)
    else:
        raise AssertionError('待核查不能直接完成')
    assert blocked == original
    yes, no = (deepcopy(original), deepcopy(original))
    confirm_tool(yes, True)
    confirm_tool(no, False)
    print('正常转维修', yes, '异常只结束核查', no)
    assert yes['status'] == '待处理' and no['check_stage'] == '刀具异常'
if __name__ == '__main__':
    main()
