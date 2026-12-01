"""02-01 dict字典与函数传参｜通用例子。
输入：姓名小李、分数80的字典
预期：新结果passed=True；原字典没有被额外写字段
先看README，预测后运行；main中的断言用于自行检查。
"""

def evaluate(student):
    return {'name': student['name'], 'passed': student['score'] >= 60}

def main():
    student = {'name': '小李', 'score': 80}
    result = evaluate(student)
    print('输入', student, '输出', result)
    assert result == {'name': '小李', 'passed': True}
    assert 'passed' not in student
if __name__ == '__main__':
    main()
