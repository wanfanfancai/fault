"""06-01 状态转换表｜通用例子。
输入：未付款订单先尝试直接发货，再走合法路径
预期：非法转换不改原值；付款后才能发货
先看README，预测后运行；main中的断言用于自行检查。
"""
TRANSITIONS = {'未付款': {'已付款', '已取消'}, '已付款': {'已发货', '已取消'}}

def change(order, target):
    if target not in TRANSITIONS.get(order['status'], set()):
        raise ValueError('非法状态转换')
    order['status'] = target

def main():
    order = {'status': '未付款'}
    try:
        change(order, '已发货')
    except ValueError:
        pass
    else:
        raise AssertionError('未付款不应直接发货')
    assert order['status'] == '未付款'
    change(order, '已付款')
    change(order, '已发货')
    print(order)
    assert order['status'] == '已发货'
if __name__ == '__main__':
    main()
