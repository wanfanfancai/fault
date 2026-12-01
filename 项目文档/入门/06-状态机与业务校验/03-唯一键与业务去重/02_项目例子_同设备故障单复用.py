"""06-03 唯一键与业务去重｜项目例子。
输入：同设备两次候选故障单，再在旧单关闭后提交
预期：未关旧单复用并记备注；关闭后允许新单
先看README，预测后运行；main中的断言用于自行检查。
"""

def save(candidate, rows):
    for old in rows:
        if old['device_id'] == candidate['device_id'] and old.get('order_kind', '故障') == '故障' and (old['status'] in ('待处理', '进行中')):
            old['repeat_note'] = '本轮仍诊断为' + candidate['fault_type']
            return (old, False)
    row = dict(candidate)
    rows.append(row)
    return (row, True)

def main():
    rows = []
    candidate = {'number': 'WO-001', 'device_id': 'MOTOR-001', 'fault_type': '润滑不足', 'status': '待处理'}
    old, created = save(candidate, rows)
    assert created
    reused, created = save({**candidate, 'number': 'WO-002'}, rows)
    assert not created and reused is old and (len(rows) == 1)
    print('沿用旧单', rows)
    old['status'] = '已完成'
    _, created = save({**candidate, 'number': 'WO-003'}, rows)
    assert created and len(rows) == 2
if __name__ == '__main__':
    main()
