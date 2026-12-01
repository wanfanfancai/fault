"""06-03 唯一键与业务去重｜通用例子。
输入：同一学号报名两次，再用另一学号报名
预期：同学号只一条，另一学号新增
先看README，预测后运行；main中的断言用于自行检查。
"""

def register(student_id, rows):
    for row in rows:
        if row['student_id'] == student_id:
            return (row, False)
    row = {'student_id': student_id, 'status': '已报名'}
    rows.append(row)
    return (row, True)

def main():
    rows = []
    first, created = register('S001', rows)
    assert created
    second, created = register('S001', rows)
    print(rows)
    assert not created and first is second and (len(rows) == 1)
    register('S002', rows)
    assert len(rows) == 2
if __name__ == '__main__':
    main()
