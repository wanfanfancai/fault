"""06-01 状态转换表｜项目例子。
输入：待处理工单先尝试直接完成，再开始后完成
预期：未开始不能直接完工；合法路径成功
先看README，预测后运行；main中的断言用于自行检查。
"""
TRANSITIONS = {'待处理': {'进行中', '已取消'}, '进行中': {'已完成', '已取消'}}

def change(order, target):
    if target not in TRANSITIONS.get(order['status'], set()):
        raise ValueError('非法工单状态转换')
    order['status'] = target

def main():
    order = {'order_number': 'WO-001', 'status': '待处理'}
    try:
        change(order, '已完成')
    except ValueError:
        pass
    else:
        raise AssertionError('待处理不能直接完成')
    assert order['status'] == '待处理'
    change(order, '进行中')
    change(order, '已完成')
    print(order)
    assert order['status'] == '已完成'
if __name__ == '__main__':
    main()
