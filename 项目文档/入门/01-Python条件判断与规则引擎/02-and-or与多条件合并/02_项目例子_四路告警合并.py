"""01-02 and-or与多条件合并｜项目例子。
输入：正常、警告、温度严重且电流警告、低压严重四种输入
预期：严重不会被警告覆盖；压力比较方向相反
先看README，预测后运行；main中的断言用于自行检查。
"""

def level(temperature, vibration, current, pressure):
    if temperature >= 100 or vibration >= 8 or current >= 200 or (pressure <= 2):
        return '严重'
    if temperature >= 80 or vibration >= 5 or current >= 150 or (pressure <= 3):
        return '警告'
    return '正常'

def main():
    cases = [((60, 2, 100, 5), '正常'), ((88, 7.2, 130, 4.8), '警告'), ((100, 2, 160, 5), '严重'), ((60, 2, 100, 1.8), '严重')]
    for values, expected in cases:
        actual = level(*values)
        print(values, '→', actual)
        assert actual == expected
if __name__ == '__main__':
    main()
