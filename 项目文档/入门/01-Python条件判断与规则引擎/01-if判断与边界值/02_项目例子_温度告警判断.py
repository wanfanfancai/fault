"""01-01 if判断与边界值｜项目例子。
输入：温度79.9、80、99.9、100
预期：分别正常、警告、警告、严重
先看README，预测后运行；main中的断言用于自行检查。
"""

def temperature_level(value):
    if value >= 100:
        return '严重'
    elif value >= 80:
        return '警告'
    return '正常'

def main():
    for value, expected in [(79.9, '正常'), (80, '警告'), (99.9, '警告'), (100, '严重')]:
        result = temperature_level(value)
        print(value, '→', result)
        assert result == expected
if __name__ == '__main__':
    main()
