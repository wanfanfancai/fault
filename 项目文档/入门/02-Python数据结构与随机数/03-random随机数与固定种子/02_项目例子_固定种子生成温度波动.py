"""02-03 random随机数与固定种子｜项目例子。
输入：基线65度、噪声±5、种子42
预期：同样调用可复现，读数都在60—70；多抽一次则结果移位
先看README，预测后运行；main中的断言用于自行检查。
"""

# 课堂提示：
# 先多抽一次，序列位置改变。

import random

def temperatures(seed):
    rng = random.Random(seed)
    return [65 + rng.uniform(-5, 5) for _ in range(5)]

def main():
    first, second = (temperatures(42), temperatures(42))
    print('正常波动', first)
    assert first == second and all((60 <= v <= 70 for v in first))
    rng = random.Random(42)
    rng.uniform(-5, 5)
    shifted = [65 + rng.uniform(-5, 5) for _ in range(5)]
    assert shifted != first
    print('多抽一次后', shifted)
if __name__ == '__main__':
    main()
