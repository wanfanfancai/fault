"""01-01 if判断与边界值｜通用例子。
输入：59.9、60、89.9、90分
预期：分别是不及格、及格、及格、优秀
先看README，预测后运行；main中的断言用于自行检查。
"""

def grade(score):
    if score >= 90:
        return '优秀'
    elif score >= 60:
        return '及格'
    return '不及格'

def main():
    for score, expected in [(59.9, '不及格'), (60, '及格'), (89.9, '及格'), (90, '优秀')]:
        result = grade(score)
        print(score, '→', result)
        assert result == expected
if __name__ == '__main__':
    main()
