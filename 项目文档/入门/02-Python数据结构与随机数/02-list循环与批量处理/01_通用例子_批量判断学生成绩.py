"""02-02 list循环与批量处理｜通用例子。
输入：两名学生80分与50分
预期：输出两条结果，只过滤出乙需要补考
先看README，预测后运行；main中的断言用于自行检查。
"""

def main():
    students = [{'name': '甲', 'score': 80}, {'name': '乙', 'score': 50}]
    results = []
    for student in students:
        results.append({'name': student['name'], 'passed': student['score'] >= 60})
    failed = [r['name'] for r in results if not r['passed']]
    print(results, '需要补考', failed)
    assert failed == ['乙'] and len(results) == 2
if __name__ == '__main__':
    main()
