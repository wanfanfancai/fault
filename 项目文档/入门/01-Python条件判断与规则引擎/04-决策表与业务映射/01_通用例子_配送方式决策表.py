"""01-04 决策表与业务映射｜通用例子。
输入：加急与否、重量20和20.1
预期：20不属于>20，两个边界映射不同配送方式
先看README，预测后运行；main中的断言用于自行检查。
"""

def shipping(urgent, weight):
    if urgent:
        return '加急货运' if weight > 20 else '加急快递'
    return '普通货运' if weight > 20 else '普通快递'

def main():
    cases = [(True, 20, '加急快递'), (True, 20.1, '加急货运'), (False, 5, '普通快递')]
    for urgent, weight, expected in cases:
        actual = shipping(urgent, weight)
        print(urgent, weight, '→', actual)
        assert actual == expected
if __name__ == '__main__':
    main()
