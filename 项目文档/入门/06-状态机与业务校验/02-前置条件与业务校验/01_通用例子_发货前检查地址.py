"""06-02 前置条件与业务校验｜通用例子。
输入：已付款但没有地址的订单，再补上地址
预期：无地址拒绝并保留状态；补齐后发货
先看README，预测后运行；main中的断言用于自行检查。
"""

def ship(order):
    if order['status'] != '已付款':
        raise ValueError('未付款不能发货')
    if not order.get('address'):
        raise ValueError('没有地址不能发货')
    order['status'] = '已发货'

def main():
    order = {'status': '已付款', 'address': ''}
    try:
        ship(order)
    except ValueError as exc:
        print(exc)
    else:
        raise AssertionError('缺地址应拒绝')
    assert order['status'] == '已付款'
    order['address'] = '教学地址'
    ship(order)
    assert order['status'] == '已发货'
if __name__ == '__main__':
    main()
