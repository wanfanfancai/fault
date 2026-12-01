"""02-03 random随机数与固定种子｜通用例子。
输入：种子42生成五个骰子点数，再重复一次
预期：同种子同调用顺序得到同序列，换种子结果不同
先看README，预测后运行；main中的断言用于自行检查。
"""
import random

def roll(seed):
    rng = random.Random(seed)
    return [rng.randint(1, 6) for _ in range(5)]

def main():
    first, second = (roll(42), roll(42))
    print(first, second)
    assert first == second and all((1 <= n <= 6 for n in first))
    assert roll(7) != first
if __name__ == '__main__':
    main()
